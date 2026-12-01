"""Read-only native stream tee and the original v2 supplemental observations.

Commands, replies and unittest assertions are untouched. This wrapper retains
the v2 history ok/dump/physical-dispatch and cold real-generation checks when
re-running those controls against the current delivery instead of a private
author commit. It is not a browser or formal mutation-evidence receipt.
"""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import sys

ROOT=Path(__file__).resolve().parents[2]
SUITE='tests/test_derived_host_read_model.py'

def fingerprint(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

def history(directory,action,phase):
    observed=[]
    for file in sorted(directory.glob('session-*/receipts.json')):
        rows=json.loads(file.read_text());trace=(file.parent/'native.stderr').read_text()
        for index,row in enumerate(rows):
            if row['command']!='line '+action:continue
            earlier=[item for item in rows[:index] if item['command']=='dump']
            later=[item for item in rows[index+1:] if item['command']=='dump']
            assert earlier and later,'R205D_HISTORY_DUMP_OBSERVATION_MISSING'
            before,after=earlier[-1]['reply']['text'],later[0]['reply']['text']
            item={'session':file.parent.name,'command':row['command'],'reply':row['reply'],
                  'beforeDump':fingerprint(before.encode()),'afterDump':fingerprint(after.encode()),
                  'worldChanged':before!=after,
                  'physicalSkipObserved':'R205D_HISTORY_DISPATCH_SKIPPED action='+action in trace,
                  'trace':fingerprint((file.parent/'native.stderr').read_bytes())}
            assert row['reply'].get('ok') is True,'R205D_HISTORY_NOT_OK_IS_NOT_KILLED'
            assert item['worldChanged']==(phase!='withdrawn'),'R205D_HISTORY_EFFECT_NOT_OBSERVED'
            assert item['physicalSkipObserved']==(phase=='withdrawn'),'R205D_HISTORY_SOURCE_FAULT_NOT_OBSERVED'
            observed.append(item)
    assert len(observed)==1,'R205D_EXACT_HISTORY_COMMAND_COUNT'
    return observed[0]

def cold(directory,phase):
    observed=[]
    for file in sorted(directory.glob('session-*/receipts.json')):
        rows=json.loads(file.read_text())
        if not any(item['command'].startswith('loadfile ') for item in rows):continue
        counts=[item['reply']['generatorInvocations'] for item in rows
                if item['command'].startswith('framing-template-read ')]
        trace=(file.parent/'native.stderr').read_text()
        observed.append({'session':file.parent.name,'generatorInvocations':counts,
                         'stderr':fingerprint((file.parent/'native.stderr').read_bytes()),
                         'realGeneratorExecution':'R205D_COLD_GENERATOR_EXECUTED function=wood_flat_build members=33 invocations=1' in trace})
    assert len(observed)==1 and observed[0]['generatorInvocations']==([1] if phase=='withdrawn' else [0]),'R205D_COLD_COUNTER_NOT_OBSERVED'
    assert observed[0]['realGeneratorExecution']==(phase=='withdrawn'),'R205D_REAL_GENERATOR_EXECUTION_NOT_OBSERVED'
    return observed[0]

def test_child(directory,case):
    directory.mkdir(parents=True)
    sys.path[:0]=[str(ROOT/'tests'),str(ROOT)]
    import test_timber_edit
    original_init=test_timber_edit.Session.__init__
    original_stop=test_timber_edit.Session.stop
    sessions=[]
    class ReadTee:
        def __init__(self,stream,path):
            self.stream=stream;self.raw=path.open('w',encoding='utf-8',newline='')
        def readline(self,*args,**kwargs):
            value=self.stream.readline(*args,**kwargs);self.raw.write(value);self.raw.flush();return value
        def close(self):
            self.raw.close();return self.stream.close()
        def __getattr__(self,name):return getattr(self.stream,name)
    def observe_init(session,executable):
        original_init(session,executable)
        session._r205d_path=directory/('session-%02d'%len(sessions))
        session._r205d_path.mkdir();sessions.append(session)
        session.process.stdout=ReadTee(session.process.stdout,session._r205d_path/'native.stdout')
    def observe_stop(session):
        save(session._r205d_path/'receipts.json',session.receipts)
        session.stderr.flush();session.stderr.seek(0)
        (session._r205d_path/'native.stderr').write_text(session.stderr.read(),encoding='utf-8',newline='')
        return original_stop(session)
    test_timber_edit.Session.__init__=observe_init
    test_timber_edit.Session.stop=observe_stop
    sys.argv=[str(ROOT/SUITE),case,'-v']
    runpy.run_path(str(ROOT/SUITE),run_name='__main__')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--test',required=True)
    args=parser.parse_args()
    assert args.test=='DerivedHostReadModel.test_R205D_v1_host_dimensions_lifecycle','R205D_SUPPLEMENTAL_EXACT_CASE'
    test_child(args.out.resolve(),args.test)
