"""Actual 0/1/0 probes for H2 batch host and private-file cleanup guards.

Every mutation is a fresh private file. Actual named assertion errors are
required; import/setup/native death/timeouts are BLOCKED. This driver never
updates formal evidence or costs and does not compile a binary.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parents[2]
SESSION = 'geometry-web/framing-template-batch-session.js'
TRANSPORT = 'geometry-web/framing_template_batch_transport.py'
WORKSPACE = 'geometry-web/framing-template-batch-workspace.js'
CASES = {
    'H2_BATCH_CANCEL_SINGLE_FLIGHT': {'file':SESSION,
        'old':"if(['reading','previewing','confirming','cancelling','unknown'].includes(this.phase))throw fail('FT_BATCH_PENDING'",
        'new':"if(['reading','previewing','confirming','unknown'].includes(this.phase))throw fail('FT_BATCH_PENDING'",
        'test':'H2_BH13','marker':'H2_BATCH_CANCEL_SINGLE_FLIGHT'},
    'H2_BATCH_AUTO_CANCEL_UNKNOWN': {'file':SESSION,
        'old':"if(this.phase!=='unknown')this.phase=nextPhase;",
        'new':'this.phase=nextPhase;',
        'test':'H2_BH14','marker':'H2_BATCH_INVALID_CLEANUP_UNKNOWN_RETAINED'},
    'H2_BATCH_UNTRUSTED_CANCEL_ONLY': {'file':SESSION,
        'old':"this.phase='cancel-required';await this.cancel();",
        'new':"this.phase='confirmable';await this.cancel();",
        'test':'H2_BH16','marker':'H2_BATCH_UNTRUSTED_CANDIDATE_STAYS_NONCONFIRMABLE'},
    'H2_BATCH_UNKNOWN_UI_SOURCES': {'file':WORKSPACE,
        'old':'if(result.ok)clearCancelledSources(v);',
        'new':'clearCancelledSources(v);',
        'test':'H2_BH17','marker':'H2_BATCH_UNKNOWN_CANCEL_KEEPS_UI_SOURCES'},
    'H2_BATCH_PROVEN_CANCEL_SOURCES': {'file':WORKSPACE,
        'old':"if(active?.session===s&&command.startsWith('framing-template-batch-cancel ')&&result?.ok)clearCancelledSources(active);",
        'new':'/* withdrawn recovery source cleanup */',
        'test':'H2_BH19','marker':'H2_BATCH_PROVEN_CANCEL_CLEARS_UI_SOURCES'},
    'H2_BATCH_MALFORMED_ROW_CLEANUP': {'file':SESSION,
        'old':'catch{return false;} // A malformed owned reply must still reach exact-token cleanup.',
        'new':'catch(error){throw error;} // withdrawn malformed-reply cleanup path',
        'test':'H2_BH07','marker':'H2_BATCH_HOST_ROW_CONTRACT'},
    'H2_BATCH_HOST_TUPLE': {'file':SESSION,
        'old':'ALLOWED.includes(S.templateKey(t))&&F.availability({template:t}).canGenerate',
        'new':'F.availability({template:t}).canGenerate',
        'test':'H2_BH01','marker':'H2_BATCH_EXACT_TUPLE'},
    'H2_BATCH_HOST_CANCEL': {'file':SESSION,
        'old':'const command=`framing-template-batch-cancel ${this.candidate.token} ${this.ownerKey}`;',
        'new':'const command=`framing-template-batch-confirm ${this.candidate.token} ${this.ownerKey}`;',
        'test':'H2_BH05','marker':'H2_BATCH_CANCEL_ZERO_WRITE'},
    'H2_BATCH_HOST_COMPLETE_ROW': {'file':SESSION,
        'old':'row.session.validCandidate({ok:true,ownerKey:r.ownerKey,preview:f.preview})',
        'new':'true /* withdrawn complete single-face candidate contract */',
        'test':'H2_BH07','marker':'H2_BATCH_HOST_ROW_CONTRACT'},
    'H2_BATCH_CLEANUP_REPLY': {'file':TRANSPORT,
        'old':'            except OSError:\n',
        'new':'            except OSError:\n                raise\n',
        'test':'test_W814_transport_reaches_native_and_cleans_private_file_on_error',
        'marker':'W8_CLEANUP_FAILURE_KEEPS_CANDIDATE_REPLY'},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n',newline='\n')


def copy_node_closure(path, output, manifest):
    relative=path.relative_to(ROOT)
    if str(relative) in manifest:
        return
    data=path.read_bytes();manifest[str(relative)]=sha(data)
    target=output / relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    if path.suffix not in ('.js','.cjs'):
        return
    for reference in re.findall(r"\brequire\(['\"](\.[^'\"]+)['\"]\)",data.decode()):
        dependency=(path.parent / reference).resolve()
        if not dependency.suffix:
            dependency=dependency.with_suffix('.js')
        copy_node_closure(dependency,output,manifest)


def tap_result(stdout, case, exit_code):
    # Only a real failing TAP test's diagnostic error and ERR_ASSERTION code
    # are inspected; source listing or a matching passed-test title is no kill.
    failures = []
    for match in re.finditer(r'(?ms)^not ok \d+ - ([^\n]+)\n(.*?)(?=^(?:ok|not ok) \d+ - |^1\.\.|\Z)',stdout):
        title, block = match.groups()
        error = re.search(r'(?m)^  error: (.*)$',block)
        message = ''
        if error:
            rest = block[error.end()+1:]
            message = error.group(1)
            if message in ('|','|-','>','>-'):
                message = '\n'.join(line[4:] for line in rest.splitlines() if line.startswith('    '))
        failures.append({'test':title,'message':message,
                         'named':title.startswith(case['test']+' ') and
                                 case['marker'] in message and
                                 re.search(r"(?m)^  code: ['\"]?ERR_ASSERTION['\"]?$",block) is not None})
    if exit_code==0 and re.search(r'(?m)^# fail 0$',stdout) and re.search(r'(?m)^# pass 1$',stdout):
        return {'status':'PASS','exit':0,'failures':failures}
    if exit_code==1 and len(failures)==1 and failures[0]['named']:
        return {'status':'NAMED_ASSERTION_FAILURE','exit':1,'failures':failures}
    return {'status':'BLOCKED','exit':2,'failures':failures}


def cleanup_probe(binary, output):
    path = ROOT / 'tests/diagnostics/w8_batch_withdrawals.py'
    spec = importlib.util.spec_from_file_location('h2_batch_original_assertion_probe',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    case = CASES['H2_BATCH_CLEANUP_REPLY']
    module.CASES['H2_BATCH_CLEANUP_REPLY'] = {'tests':{case['test']:(case['marker'],)}}
    return module.probe('H2_BATCH_CLEANUP_REPLY',binary.resolve(),output.resolve())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--bridge',type=Path,required=True)
    parser.add_argument('--only',action='append',choices=tuple(CASES))
    parser.add_argument('--probe-cleanup',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.probe_cleanup:
        return cleanup_probe(args.bridge,args.out)
    if args.out.exists():
        parser.error('Use a fresh output path; previous results are immutable')
    args.out.mkdir(parents=True)
    if not args.bridge.is_file():
        parser.error('A real native bridge is required')
    names=args.only or list(CASES)
    originals={name:(ROOT / CASES[name]['file']).read_bytes() for name in names}
    for name,data in originals.items():
        if data.count(CASES[name]['old'].encode())!=1:
            raise RuntimeError('Expected one real source anchor: '+name)
    report={'schema':'h2-batch-host-withdrawals/1','status':'BLOCKED','cases':[],
            'binary_sha256':sha(args.bridge.read_bytes()),'driver_sha256':sha(Path(__file__).read_bytes())}
    try:
        with tempfile.TemporaryDirectory(prefix='h2-batch-host-withdraw-') as temporary:
            directory=Path(temporary)
            closure={}
            for filename in ('framing-recipes.js','framing-template-session.js'):
                copy_node_closure(ROOT / 'geometry-web' / filename,directory,closure)
            report['node_dependency_sha256']=closure
            for name in names:
                case=CASES[name];original=originals[name]
                withdrawn=original.replace(case['old'].encode(),case['new'].encode())
                target=directory / case['file']
                target.parent.mkdir(parents=True,exist_ok=True)
                row={'name':name,'file':case['file'],'phases':[],'status':'BLOCKED'};report['cases'].append(row)
                for phase in ('baseline','withdrawn','restored'):
                    target.write_bytes(withdrawn if phase=='withdrawn' else original)
                    raw=args.out / name / phase;raw.mkdir(parents=True)
                    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',GEOMETRY_TEST_BRIDGE=str(args.bridge.resolve()))
                    if case['file']==TRANSPORT:
                        env['GEOMETRY_TEST_BATCH_TRANSPORT']=str(target)
                        env['GEOMETRY_W8_RECEIPTS']=str(raw / 'native-commands')
                        command=[sys.executable,'-B',str(Path(__file__)),'--probe-cleanup','--bridge',str(args.bridge.resolve()),'--out',str(raw / 'probe.json')]
                    else:
                        env['GEOMETRY_TEST_BATCH_WORKSPACE' if case['file']==WORKSPACE else 'GEOMETRY_TEST_BATCH_SESSION']=str(target)
                        command=['node','--test','--test-reporter=tap','--test-name-pattern=^'+case['test']+' ',str(ROOT / 'tests/test_framing_template_batch_session.js')]
                    result=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,timeout=300)
                    (raw / 'stdout.txt').write_bytes(result.stdout);(raw / 'stderr.txt').write_bytes(result.stderr)
                    if case['file']==TRANSPORT and (raw / 'probe.json').is_file():
                        observed=json.loads((raw / 'probe.json').read_bytes())
                    elif case['file'] in (SESSION, WORKSPACE):
                        observed=tap_result(result.stdout.decode(errors='replace'),case,result.returncode)
                    else:
                        observed={'status':'BLOCKED','exit':2}
                    expected=1 if phase=='withdrawn' else 0
                    item={'phase':phase,'source_sha256':sha(target.read_bytes()),'process_exit':result.returncode,
                          'command':command,'expected_exit':expected,'observed':observed}
                    row['phases'].append(item)
                    save(raw / 'result.json',item)
                    if result.returncode!=expected or observed.get('exit')!=expected:
                        raise RuntimeError('Actual named 0/1/0 not reached: '+name+'/'+phase)
                if target.read_bytes()!=original:
                    raise RuntimeError('Restored source differs: '+name)
                row['status']='PASS'
                print(name+' baseline=0 withdrawn=1 restored=0',flush=True)
            report['status']='PASS'
    except Exception:
        report['error']=traceback.format_exc()
        raise
    finally:
        save(args.out / 'report.json',report)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
