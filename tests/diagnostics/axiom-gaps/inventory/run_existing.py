"""Replay exact mutations against existing behavior tests in a private source copy.

The main checkout is only read. Compile/import/timeout failures are BLOCKED,
not killed. Every successful run retains raw baseline, mutant and restored logs.
These observations are local audit evidence, not the official mutation ledger.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def copy_sources(destination, extra_fixtures=(), requested_tests=()):
    tracked = subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    prefixes=('geometry-core/','geometry-app/','geometry-templates/','geometry-web/','tests/')
    forbidden={'evidence','release-evidence','node_modules','docs','screens','witness','native-costs.d','registry-evidence','domain-decoupling'}
    for name in tracked:
        path=Path(name)
        native_closure = name.startswith(('geometry-core/','geometry-web/','geometry-templates/')) and path.suffix in {'.c','.h','.inc'} and 'vendor' not in path.parts
        if not name or forbidden.intersection(path.parts) and not native_closure: continue
        if name in {'公理層.md','current_geometry.c'} or (name.startswith(prefixes) and path.suffix in {'.py','.js','.cjs','.mjs','.json','.c','.h','.inc','.scene','.html','.css','.pdf'}):
            source=ROOT/name
            if not source.is_file(): continue
            target=destination/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
    for name in extra_fixtures:
        target=destination/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT))
    for name in requested_tests:
        target=destination/name
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,target)
    # New diagnostic helpers are not tracked until the delivery commit.
    helper=destination/'audit-helper'
    helper.mkdir()
    for name in ('node_reporter.mjs','python_judge.py'):
        shutil.copyfile(HERE/name,helper/name)

def assert_fail(error):
    if not isinstance(error,dict): return False
    if error.get('code')=='ERR_ASSERTION' or error.get('name')=='AssertionError': return True
    return assert_fail(error.get('cause'))

def judge_node(receipt, code):
    events=[json.loads(line) for line in receipt.read_text().splitlines() if line.strip()]
    summaries=[e for e in events if e['type']=='test:summary']
    summary=summaries[-1] if summaries else {}
    counts=summary.get('counts',{})
    failures=[e for e in events if e['type']=='test:fail']
    passes=[e for e in events if e['type']=='test:pass']
    clean=not counts.get('cancelled',1) and not counts.get('skipped',1) and not counts.get('todo',1)
    if not summary or not counts.get('tests') or not clean: return 'blocked',failures
    if code==0 and not failures and counts.get('failed')==0: return 'green',[]
    if code==1 and failures and all(assert_fail(e['error']) for e in failures): return 'red',failures
    return 'blocked',failures

def judge_python(receipt, code):
    obj=json.loads(receipt.read_text())
    if not obj['run'] or obj['errors'] or obj['skips']: return 'blocked',obj['events']
    if code==0 and not obj['failures']: return 'green',[]
    if code==1 and obj['failures'] and all(e['type']=='failure' and e['exception']=='AssertionError' for e in obj['events']):
        return 'red',obj['events']
    return 'blocked',obj['events']

def run(root, row, folder, phase, binary, bridge=None):
    receipt=folder/(phase+'.receipt.jsonl' if row['runtime']=='node' else phase+'.receipt.json')
    if row['runtime']=='node':
        command=['node','--test','--test-reporter=tap',
                 '--test-reporter='+str(root/'audit-helper/node_reporter.mjs'),
                 '--test-reporter-destination=stdout','--test-reporter-destination='+str(receipt)]
        if row.get('pattern'): command.append('--test-name-pattern='+row['pattern'])
        command.extend(row['tests'])
    else:
        command=[sys.executable,'-B',str(root/'audit-helper/python_judge.py'),row['tests'][0],str(receipt),*row.get('methods',[])]
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    if binary: env['GEOMETRY_MODEL_BASE']=str(binary)
    if bridge: env['GEOMETRY_TEST_BRIDGE']=str(bridge)
    try:
        result=subprocess.run(command,cwd=root,env=env,text=True,capture_output=True,timeout=row.get('timeout',180))
        (folder/(phase+'.stdout.log')).write_text(result.stdout)
        (folder/(phase+'.stderr.log')).write_text(result.stderr)
        status,failures=(judge_node if row['runtime']=='node' else judge_python)(receipt,result.returncode) if receipt.exists() else ('blocked',[])
        return {'command':command,'exit':result.returncode,'status':status,'failures':failures,
                'stdout_sha256':digest(result.stdout.encode()),'stderr_sha256':digest(result.stderr.encode())}
    except (OSError,subprocess.TimeoutExpired,ValueError) as error:
        (folder/(phase+'.error.log')).write_text(str(error))
        return {'command':command,'status':'blocked','error':str(error)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,default=HERE/'existing_mutations.json')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--only',nargs='*')
    parser.add_argument('--model-base',type=Path)
    parser.add_argument('--bridge',type=Path)
    args=parser.parse_args()
    args.out=args.out.resolve()
    if args.model_base: args.model_base=args.model_base.resolve()
    if args.bridge: args.bridge=args.bridge.resolve()
    rows=json.loads(args.manifest.read_text())
    rows=[r for r in rows if not args.only or r['id'] in args.only]
    args.out.mkdir(parents=True,exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory(prefix='axiom-existing-') as tmp:
        root=Path(tmp);copy_sources(root,sorted({name for row in rows for name in row.get('extra_fixtures',[])}),
                                  sorted({name for row in rows for name in row['tests']}))
        for row in rows:
            folder=args.out/row['id'];folder.mkdir(exist_ok=True)
            source=root/row['source'];original=source.read_bytes();text=original.decode().replace('\r\n','\n')
            report={**row,'source_sha256':digest(original),'source_line':text[:text.index(row['old'])].count('\n')+1 if row['old'] in text else None}
            if text.count(row['old'])!=1:
                report.update(verdict='invalid',reason='anchor count '+str(text.count(row['old'])))
            else:
                try:
                    baseline=run(root,row,folder,'baseline',args.model_base,args.bridge)
                    report['baseline']=baseline
                    if baseline['status']!='green': report['verdict']='blocked'
                    else:
                        changed=text.replace(row['old'],row['new'],1).encode()
                        source.write_bytes(changed)
                        report['mutant_sha256']=digest(changed)
                        report['mutant']=run(root,row,folder,'mutant',args.model_base,args.bridge)
                        source.write_bytes(original)
                        report['restored']=run(root,row,folder,'restored',args.model_base,args.bridge)
                        report['verdict']=('killed' if report['mutant']['status']=='red' else 'survived' if report['mutant']['status']=='green' else 'blocked') if report['restored']['status']=='green' else 'blocked'
                finally: source.write_bytes(original)
            (folder/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
            results.append(report)
            (args.out/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
            print(row['id'],report['verdict'],flush=True)
    return 0

if __name__=='__main__': raise SystemExit(main())
