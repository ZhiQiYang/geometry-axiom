"""Named PF4B App contract withdrawals against private source copies.

This diagnoses test sensitivity. It never edits the serving product tree and is
not a substitute for native, shared registry, or real Chromium acceptance.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
CASES = [
    ('PF4B_AXIS_EXACT', 'geometry-web/panel-fill-snapshot-session.js',
     'Number.isSafeInteger(d.anchor)', 'true', 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_COMPLETE_INDEPENDENT_NATIVE_SHAPE'),
    ('PF4B_SOURCE_PIN', 'geometry-web/panel-fill-snapshot-session.js',
     'same(withoutGeometry(p.before),this.sources)', 'true', 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_COMPLETE_INDEPENDENT_NATIVE_SHAPE'),
    ('PF4B_RECEIPT_ORIGIN', 'geometry-web/panel-fill-snapshot-session.js',
     "||originSession!==this.owner.session)return false; // PF4B_APP_EXACT_ORIGIN_RECEIPT",
     ")return false; // PF4B_APP_EXACT_ORIGIN_RECEIPT", 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_UNKNOWN_ORIGIN_RECEIPT_ONCE'),
    ('PF4B_HOST_REJECTED_LEASE', 'geometry-web/reference-workspace.js',
     "if(stamp?.pf4bPreview&&result?.ok===false){timberPreview=stamp.pf4bPreview;timberPreview.token=null;}",
     '/* withdrawn PF4B failed-confirm lease restoration */', 'GEOMETRY_TEST_REFERENCE_WORKSPACE',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_HOST_SHARED_EXACT_LEASE'),
    ('PF4B_CANCEL_RECEIPT', 'geometry-web/app.js',
     'originSession && (snapshotCommand || /', 'originSession && (false || /', 'GEOMETRY_TEST_APP',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_CANCEL_REQUEST_HAS_ORIGIN_RECEIPT'),
    ('PF4B_LOADING_RETIREMENT', 'geometry-web/panel-fill-snapshot-workspace.js',
     "!['ready','loading'].includes(connection.phase)", "connection.phase!=='ready'", 'GEOMETRY_TEST_PF4B_WORKSPACE',
     'tests/test_panel_fill_snapshot_workspace.js', 'PF4B_APP_WORKSPACE_LOADING_RETIRED_EXACT_CLEANUP'),
    ('PF4B_MISSING_TOKEN_RECEIPT', 'geometry-web/app.js',
     'if(!result.ok)return true;', 'return true;', 'GEOMETRY_TEST_APP',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_PREVIEW_MISSING_TOKEN_RECOVERS_ORIGINAL_RECEIPT'),
    ('H4_PF4B_PREFLIGHT_BEFORE_LEASE', 'geometry-web/panel-fill-snapshot-session.js',
     "await this.host.prepareExternalPreview({kind:'pf4b'}); // H4_PF4B_PREFLIGHT_BEFORE_LEASE",
     '/* withdrawn central preflight */', 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_PREFLIGHT_WAITS_WITHOUT_LEASE_OR_POST'),
    ('H4_PF4B_SESSION_EXACT_OWNER', 'geometry-web/panel-fill-snapshot-session.js',
     ',this.owner.session,this.lease); // H4_PF4B_TRANSPORT_EXACT_OWNER',
     ',this.owner.session); // H4_PF4B_TRANSPORT_EXACT_OWNER', 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_EXACT_INPUT_NATIVE_VALUES'),
    ('H4_PF4B_POST_AFTER_WAIT_OWNER', 'geometry-web/app.js',
     'ReferenceWorkspace.assertTimberPreview(owner); // H4_PF4B_POST_AFTER_WAIT_EXACT_OWNER',
     '/* withdrawn exact post-wait owner check */', 'GEOMETRY_TEST_APP',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_POST_RECHECKS_EXACT_OWNER_AFTER_PREFLIGHT'),
    ('H4_PF4B_POST_BODY_PIN', 'geometry-web/app.js',
     "||JSON.stringify(body)!==bodyText) // H4_PF4B_POST_SOURCE_PIN",
     ") // H4_PF4B_POST_SOURCE_PIN", 'GEOMETRY_TEST_APP',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_POST_RECHECKS_SESSION_AND_BODY_AFTER_PREFLIGHT'),
    ('H4_PF4B_RECOVERY_CONTINUES', 'geometry-web/app.js',
     'continue; // H4_PF4B_INCOMPLETE_RECEIPT_CONTINUES_WITHOUT_ACK',
     "throw new Error('原快照回執的候選識別仍不完整');", 'GEOMETRY_TEST_APP',
     'tests/test_panel_fill_snapshot_host.js', 'PF4B_APP_MALFORMED_RECEIPT_DRAINS_OTHER_REQUESTS_BEFORE_ERROR'),
    ('H4_PF4B_RECOVERY_TOKEN_GUARD', 'geometry-web/panel-fill-snapshot-session.js',
     "check(!result?.ok||token(result.preview?.token)!==null,'原快照回執的候選識別仍不完整，保留原回執與清理權。'); // H4_PF4B_RECOVERY_TOKEN_REQUIRED",
     '/* withdrawn malformed receipt guard */', 'GEOMETRY_TEST_PF4B_SESSION',
     'tests/test_panel_fill_snapshot_session.js', 'PF4B_APP_RECOVER_MALFORMED_RETAINS_ORIGINAL_COMMAND'),
]


def run_stage(out, name, stage, command, env, variable, source, marker, expected_code):
    started = time.monotonic()
    result = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=60)
    output = result.stdout
    log = name + '.' + stage + '.log'
    (out / log).write_bytes(output)
    text = output.decode('utf-8', errors='replace')
    counts = {key: int(value) for key, value in re.findall(
        r'^# (tests|suites|pass|fail|cancelled|skipped|todo) ([0-9]+)$', text, re.MULTILINE)}
    executed, skipped = [], []
    for status, label in re.findall(r'^(not ok|ok) [0-9]+ - (.+)$', text, re.MULTILINE):
        title, separator, directive = label.partition(' # ')
        row = {'name': title, 'passed': status == 'ok'}
        if separator and directive.startswith(('SKIP', 'TODO')):
            skipped.append({**row, 'directive': directive})
        else:
            executed.append(row)
    named = [row for row in executed if row['name'] == marker]
    named_executed = len(named) == 1
    expected_pass = expected_code == 0
    accepted = (result.returncode == expected_code and named_executed
                and named[0]['passed'] == expected_pass
                and len(executed) > 1
                and counts.get('pass', 0) + counts.get('fail', 0) == len(executed)
                and (counts.get('fail') == 0 if expected_pass else counts.get('fail', 0) > 0)
                and counts.get('cancelled') == 0
                and counts.get('tests') == len(executed)
                and not skipped and counts.get('skipped', 0) + counts.get('todo', 0) == 0
                and not any(error in text for error in ['SyntaxError', 'ReferenceError', 'TypeError', 'MODULE_NOT_FOUND']))
    receipt = {'stage': stage, 'command': command, 'cwd': str(ROOT),
               'sourceOverride': {variable: env[variable]},
               'sourceSha256': hashlib.sha256(source).hexdigest(),
               'expectedReturncode': expected_code, 'returncode': result.returncode,
               'wallMs': round((time.monotonic() - started) * 1000, 3),
               'rawLog': log, 'rawBytes': len(output), 'rawSha256': hashlib.sha256(output).hexdigest(),
               'counts': counts, 'executedTests': executed, 'skippedTests': skipped,
               'namedTestExecutedExactlyOnce': named_executed, 'accepted': accepted}
    (out / (name + '.' + stage + '.receipt.json')).write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(); args.out.mkdir(parents=True, exist_ok=True)
    records = []
    for name, relative, old, replacement, variable, test, marker in CASES:
        source_bytes = (ROOT / relative).read_bytes()
        source = source_bytes.decode('utf-8')
        if source.count(old) != 1:
            raise AssertionError(f'{name}: expected one withdrawal anchor')
        with tempfile.TemporaryDirectory(prefix='pf4b-withdraw-') as temporary:
            changed = Path(temporary) / Path(relative).name
            env = dict(os.environ, **{variable: str(changed)})
            command = ['node', '--test', '--test-reporter=tap', test]
            stages = []
            for stage, body, code in [('before', source_bytes, 0),
                                      ('mutant', source.replace(old, replacement).encode('utf-8'), 1),
                                      ('restored', source_bytes, 0)]:
                changed.write_bytes(body)
                stages.append(run_stage(args.out, name, stage, command, env, variable, body, marker, code))
            records.append({'name': name, 'source': relative,
                            'sourceSha256': hashlib.sha256(source_bytes).hexdigest(),
                            'test': test, 'testSha256': hashlib.sha256((ROOT / test).read_bytes()).hexdigest(),
                            'command': command, 'namedTest': marker,
                            'sameCommandAndSourcePath': all(s['command'] == command and
                                s['sourceOverride'] == stages[0]['sourceOverride'] for s in stages),
                            'originalRestoredExactly': stages[0]['sourceSha256'] == stages[2]['sourceSha256'],
                            'returncodes': [s['returncode'] for s in stages], 'stages': stages,
                            'detected': all(s['accepted'] for s in stages)})
    report = {'schema': 'pf4b-transaction-withdrawals/3', 'wholeSuite': True, 'cases': records,
              'allDetected': all(row['detected'] for row in records)}
    (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['allDetected'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
