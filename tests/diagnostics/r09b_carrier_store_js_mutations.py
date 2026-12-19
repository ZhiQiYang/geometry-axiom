"""S2 actual JavaScript source withdrawals over the unchanged complete T suite.

Every child emits Node's actual JUnit report. Missing imports, skips, errors,
timeouts and unrelated assertion messages are not accepted as expected reds.
This is an author diagnostic, not a formal mutation ledger or cost receipt.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
TEST = ROOT / 'tests/test_r09b_carrier_store.js'
CASES = (
    ('S2_JS_DECLARATION', 'project-store.js',
     'MODEL_CARRIER_CAPABILITIES.some(capability => !manifest.requiredCapabilities?.includes(capability))', 'false',
     'H6 S2 explicit format20 cannot repair stripped capabilities', 'H6_S2_EXPLICIT_MISSING_CAPS'),
    ('S2_JS_HASH', 'model-carrier-store.js',
     'if(await sha(new TextEncoder().encode(canonical(before)))!==entry.beforeSha256)', 'if(false)',
     'H6 S2 complete before hash is verified', 'H6_S2_NODE_BEFORE_HASH'),
    ('S2_JS_CURRENT', 'model-carrier-store.js',
     "if(!equal(omit(previous,'name'),omit(record,'name','carrierHistory')))", 'if(false)',
     'H6 S2 current identity and highwater equal final after', 'H6_S2_NODE_CURRENT_MATCHES_HISTORY'),
)
PRELOAD = """const fs=require('node:fs'),Module=require('node:module'),path=require('node:path');
const filename=process.env.H6_MUTATION_TARGET,variant=process.env.H6_MUTATION_VARIANT;
const loaded=new Module(filename,module);loaded.filename=filename;loaded.paths=Module._nodeModulePaths(path.dirname(filename));
loaded._compile(fs.readFileSync(variant,'utf8'),filename);loaded.loaded=true;require.cache[filename]=loaded;
"""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or output == ROOT or ROOT in output.parents:
        parser.error('output must be a new directory outside checkout')
    output.mkdir(parents=True)
    original_test = TEST.read_bytes()
    results = []
    for name, filename, anchor, withdrawn, method, marker in CASES:
        target = ROOT / 'geometry-web' / filename
        original = target.read_bytes()
        source = original.decode('utf-8')
        if source.count(anchor) != 1:
            raise AssertionError('H6_S2_JS_ANCHOR_UNIQUE ' + name)
        row = {'name': name, 'target': str(target.relative_to(ROOT)), 'test': str(TEST.relative_to(ROOT)),
               'sourceSha256': sha(original), 'testSha256': sha(original_test), 'method': method,
               'assertion': marker, 'runs': [], 'formalAcceptance': False}
        results.append(row)
        for phase in ('baseline', 'withdrawal', 'restore'):
            variant = source.replace(anchor, withdrawn, 1) if phase == 'withdrawal' else source
            with tempfile.TemporaryDirectory(prefix='h6-s2-js-') as folder:
                folder = Path(folder)
                code, preload = folder / filename, folder / 'load.cjs'
                code.write_text(variant, newline='\n')
                preload.write_text(PRELOAD, newline='\n')
                env = {**os.environ, 'H6_MUTATION_TARGET': str(target), 'H6_MUTATION_VARIANT': str(code),
                       'PYTHONDONTWRITEBYTECODE': '1'}
                command = ['node', '--require', str(preload), '--test', '--test-reporter=junit', str(TEST)]
                child = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=120)
            stem = name + '-' + phase
            (output / (stem + '.stdout.xml')).write_bytes(child.stdout)
            (output / (stem + '.stderr')).write_bytes(child.stderr)
            report = ET.fromstring(child.stdout)
            cases = report.findall('.//testcase')
            failures = [(case.get('name'), failure) for case in cases for failure in case.findall('failure')]
            if len(cases) != 12 or report.findall('.//error') or report.findall('.//skipped'):
                raise AssertionError('H6_S2_JS_EXACT_EXECUTION ' + name)
            if phase == 'withdrawal':
                if child.returncode != 1 or len(failures) != 1 or failures[0][0] != method or marker not in failures[0][1].get('message', ''):
                    raise AssertionError('H6_S2_JS_NAMED_ASSERTION ' + name + ' ' + repr([(n, f.attrib) for n, f in failures]))
            elif child.returncode != 0 or failures:
                raise AssertionError('H6_S2_JS_GREEN_PHASE ' + name)
            if target.read_bytes() != original or TEST.read_bytes() != original_test:
                raise AssertionError('H6_S2_JS_ORIGINAL_CHANGED')
            row['runs'].append({'phase': phase, 'exit': child.returncode, 'sourceSha256': sha(variant.encode()),
                                'stdoutSha256': sha(child.stdout), 'stderrSha256': sha(child.stderr)})
            (output / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
        row['exits'] = [run['exit'] for run in row['runs']]
        print(name + ' ' + '/'.join(map(str, row['exits'])), flush=True)
    (output / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
