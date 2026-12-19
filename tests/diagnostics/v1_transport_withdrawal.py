#!/usr/bin/env python3
"""V1_W07: real transport exact-limit assertion, with isolated source copies."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
CASE = 'test_declared_root_capacity_supports_512_timber_world'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--probe-root', type=Path)
    args = parser.parse_args()
    if args.probe_root:
        sys.path.insert(0,str(ROOT/'tests'))
        module = importlib.import_module('test_workspace_view')
        module.ROOT = args.probe_root.resolve()
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([module.WorkspaceViewTransport(CASE)]))
        value = {'tests':result.testsRun, 'failures':[{'case':case.id(),'traceback':trace} for case,trace in result.failures],
                 'errors':[{'case':case.id(),'traceback':trace} for case,trace in result.errors], 'skips':len(result.skipped)}
        args.out.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if result.testsRun!=1 or result.errors or result.skipped:
            return 2
        return 0 if result.wasSuccessful() else 1
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):
        raise SystemExit('output directory must be empty; preserve previous evidence')
    relative=Path('geometry-web/workspace_view_transport.py')
    original=(ROOT/relative).read_bytes()
    old=b"        maximum = declaration['workspace_view']['maxHiddenRoots']"
    new=b'        maximum = 608'
    if original.count(old)!=1:
        raise SystemExit('withdrawal target must occur exactly once')
    report={'name':'V1_W07_PYTHON_HIDDEN_LIMIT','acceptance':False,'phases':[]}
    for phase,source,want in [('before',original,0),('withdrawn',original.replace(old,new),1),('restored',original,0)]:
        directory=args.out/phase
        path=directory/'source'/relative
        path.parent.mkdir(parents=True)
        path.write_bytes(source)
        result_path=directory/'result.json'
        command=[sys.executable,'-B',str(Path(__file__).resolve()),'--probe-root',str(directory/'source'),'--out',str(result_path)]
        with (directory/'unittest.log').open('wb') as log:
            child=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=120)
        value=json.loads(result_path.read_text())
        row={'phase':phase,'exit':child.returncode,'source_sha256':hashlib.sha256(source).hexdigest(),'command':command,'result':value}
        report['phases'].append(row)
        (args.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if child.returncode!=want or value['tests']!=1 or value['errors'] or value['skips']:
            raise SystemExit('unexpected test/setup result: '+phase)
        if want==1 and (len(value['failures'])!=1 or 'KILLER[transport_root_capacity]' not in value['failures'][0]['traceback']):
            raise SystemExit('withdrawal did not reach its named assertion')
    assert report['phases'][0]['source_sha256']==report['phases'][2]['source_sha256']
    print(json.dumps({'name':report['name'],'exits':[row['exit'] for row in report['phases']],'result':'0/1/0'},ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
