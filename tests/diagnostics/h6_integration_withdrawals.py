"""Six isolated product withdrawals; structured named assertion failures only.

Reuse X2's strict classifier, including its two unrelated-error negative controls.
These raw author runs are not official census, mutation acceptance or cost receipts.
"""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile
import project_save_compat_withdrawals as strict

ROOT=Path(__file__).resolve().parents[2]
CASES=(
    ('H6_KEEP_PROJECT_REPLAY_CAPS','scenario-integration.js','test_h6_cold_open.js',
     'H6_COLD_PROJECT_CAPABILITIES_REACH_FULL_NATIVE_REPLAY','H6_S2_PROJECT_CAPABILITY_REACHES_NATIVE_REPLAY',
     '.filter(capability=>!P.MODEL_CARRIER_CAPABILITIES.includes(capability))',''),
    ('H6_PROJECT_GEOMETRY_INPUT','reference-workspace.js','test_h6_cold_open.js',
     'H6_COLD_VALID_RECORD_REPLAYS_BEFORE_UPLOAD_WITH_LEGACY_GEOMETRY_INPUT','H6_S2_VALID_COLD_OPEN_REACHES_UPLOAD',
     '    model=P.spaceModelGeometryRecord(model);\n',''),
    ('H6_NORMAL_OPEN_FULL_REPLAY','reference-workspace.js','test_h6_cold_open.js',
     'H6_COLD_VALID_RECORD_REPLAYS_BEFORE_UPLOAD_WITH_LEGACY_GEOMETRY_INPUT','H6_S2_FULL_HISTORY_BEFORE_UPLOAD',
     'if(verifyOnly || m.models.some(model=>model.schema==="geometry-saved-space-model/1")){','if(verifyOnly){'),
    ('H6_R13_S2_FORMAT_UNION','project-store.js','test_h6_project_compat.js',
     'H6_MATRIX_S2_AND_R13_room-height_COEXIST','H6_S2_R13_COEXIST:room-height',
     'carrierModels && ![PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT, RC_DATA_FORMAT].includes(manifest.format)',
     'carrierModels && manifest.format !== PROFILE_RUN_FORMAT'),
    ('H6_R13_S2_NO_CAP_REPAIR','project-store.js','test_h6_project_compat.js',
     'H6_MATRIX_S2_AND_R13_room-height_COEXIST','H6_COMBINED_NO_CAPABILITY_REPAIR',
     'Object.hasOwn(manifest, "format") && [PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT, RC_DATA_FORMAT].includes(manifest.format) && hasCarrierModels(manifest)',
     'Object.hasOwn(manifest, "format") && manifest.format === PROFILE_RUN_FORMAT && hasCarrierModels(manifest)'),
    ('H6_READER_NATIVE_PREFIX','project-store.js','test_project_store.js',
     'rejects damaged scene, source, unknown version, duplicate paths and missing source','R13_PRIOR_READER_CAPABILITIES_EXACT',
     'return [...supported, Features.Framing.CAPABILITY,',
     'return [...supported, ...carrierReaderCapabilities(), Features.Framing.CAPABILITY,'),
)

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    inputs={ROOT/'geometry-web'/row[1] for row in CASES}|{ROOT/'tests'/row[2] for row in CASES}
    hashes={str(p.relative_to(ROOT)):digest(p) for p in inputs}
    rows=[]
    with tempfile.TemporaryDirectory(prefix='h6-integration-withdrawals-') as temporary:
        scratch=Path(temporary)
        runner=strict.Runner(scratch,out)
        controls=strict.selftest(runner,strict.SOURCE.read_text())
        (out/'classifier-controls.json').write_text(json.dumps(controls,ensure_ascii=False,indent=2)+'\n')
        for name,filename,testfile,test,marker,anchor,replacement in CASES:
            target=ROOT/'geometry-web'/filename
            strict.SOURCE=target;strict.TEST='tests/'+testfile
            source=target.read_text();mutant=strict.replace_once(source,anchor,replacement)
            runner=strict.Runner(scratch,out)
            # VM browser modules read actual product source through fs, while CJS
            # modules use Module._extensions; both resolve this same exact path.
            runner.hook.write_text(runner.hook.read_text()+
                'const h6Read=fs.readFileSync.bind(fs);fs.readFileSync=function(file,...args){\n'+
                ' if(typeof file==="string"&&file==='+json.dumps(str(target))+')\n'+
                '   return h6Read('+json.dumps(str(runner.candidate))+',...args);\n'+
                ' return h6Read(file,...args);};\n')
            row={'name':name,'file':str(target.relative_to(ROOT)),'test':test,'assertion':marker,'runs':[]}
            for phase,text,expected in [('baseline',source,0),('withdrawal',mutant,1),('restore',source,0)]:
                command,code,output=runner.run(name+'.'+phase,test,text)
                strict.judge(name,phase,test,marker,expected,code,output)
                row['runs'].append({'phase':phase,'exit':code,'command':command,'sourceSha256':hashlib.sha256(text.encode()).hexdigest()})
            row['exits']=[run['exit'] for run in row['runs']];rows.append(row)
            assert hashes=={str(p.relative_to(ROOT)):digest(p) for p in inputs},'H6_WITHDRAWAL_INPUT_CHANGED'
            (out/'results.json').write_text(json.dumps({'formalAcceptance':False,'inputSha256':hashes,'cases':rows},ensure_ascii=False,indent=2)+'\n')
            print(name+' '+ '/'.join(map(str,row['exits'])),flush=True)

if __name__=='__main__':main()
