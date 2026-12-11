"""Named local source-identity withdrawals; these are not Chromium/CI receipts."""
import argparse,hashlib,json,re,shutil,subprocess
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
root=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
module='geometry-web/canvas_sections/P20550.js';fragment='geometry-web/cdp_sections.d/P20550.json';pin='geometry-core/domain-decoupling/product-architecture.d/exclusions/'+module+'.json';judge='tests/diagnostics/r03q_section_identity.cjs'
mirror=out/'mirror';originals={name:(root/name).read_bytes() for name in (module,fragment,pin,judge)}
for name,raw in originals.items():(mirror/name).parent.mkdir(parents=True,exist_ok=True);(mirror/name).write_bytes(raw)
command=['node',judge,str(mirror)];rows=[]
def run(name,expected,marker=None):
    result=subprocess.run(command,cwd=mirror,capture_output=True,timeout=30)
    for suffix,raw in [('stdout',result.stdout),('stderr',result.stderr),('exit',(str(result.returncode)+'\n').encode())]:(out/(name+'.'+suffix)).write_bytes(raw)
    row={'id':name,'command':command,'exit':result.returncode,'stdoutSha256':hashlib.sha256(result.stdout).hexdigest(),'stderrSha256':hashlib.sha256(result.stderr).hexdigest()};rows.append(row)
    assert result.returncode==expected,(name,result.returncode)
    if marker:
        failures=re.findall(r'^AssertionError \[ERR_ASSERTION\]: ([^\n]*)$',result.stderr.decode(),re.MULTILINE)
        assert len(failures)==1 and marker in failures[0],(name,result.stderr.decode())
        assert not any(code in result.stderr for code in (b'MODULE_NOT_FOUND',b'SyntaxError',b'ReferenceError',b'ENOENT')),(name,result.stderr.decode())
    print(json.dumps(row),flush=True)
mutations=[('Q_ID_FRAGMENT',fragment,lambda b:b.replace(b'"id": "P20550"',b'"id": "P2055"'),'R03Q_ID_FRAGMENT'),
 ('Q_ID_PREFIX',module,lambda b:b.replace(b"prefix:'P20550 '",b"prefix:'P2055 '"),'R03Q_ID_PREFIX'),
 ('Q_ID_EXCLUSION',pin,lambda b:json.dumps({**json.loads(b),'entry':{**json.loads(b)['entry'],'sha256':'0'*64}},ensure_ascii=False,indent=2).encode()+b'\n','R03Q_ID_EXCLUSION')]
try:
    for name,file,change,marker in mutations:
        run(name+'.before',0);modified=change(originals[file]);assert modified!=originals[file]
        (mirror/file).write_bytes(modified)
        try:run(name+'.withdrawn',1,marker)
        finally:(mirror/file).write_bytes(originals[file])
        run(name+'.restored',0)
    assert all((root/name).read_bytes()==raw for name,raw in originals.items()),'Q_ID_ORIGINAL_SOURCE_UNCHANGED'
    report={'schema':'r03q-section-identity-withdrawals/1','base':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True,timeout=30).strip(),'sourceSha256':{name:hashlib.sha256(raw).hexdigest() for name,raw in originals.items()},'acceptance':False,'results':rows,'sequences':{m[0]:[0,1,0] for m in mutations},'chromium':'not claimed by this source diagnostic'}
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
finally:shutil.rmtree(mirror)
