"""在雲端工作副本產生四個一般合併提交，驗證來源、守門及產品後才推列車。"""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys

MAIN = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
SOURCES = {512:'13d52ac73dbcdd65e1212443c9434c12d7ad4daf', 501:'25f27145c56a8379e70e451db798c689d2bab0bc', 521:'262d6663d15678ff523372d765362a0ebd79edce', 526:'c00a01b6a92791a34bc5041422cab05f9d84af17'}
DIAG = 'd90e40a81138600c92881d6b9a8a909633302084'
MEASURED_CANVAS_PATHS = {'geometry-web/canvas_sections/P5121.js','geometry-web/cdp_sections.d/P5121.json','geometry-web/cdp_sections.d/P5191.json','geometry-web/cutting_plan_test.js'} | {
    f'geometry-web/canvas-registry/costs/{section}/{artifact}/{filename}'
    for section,artifact in [('P5121','15448293690'),('P5121','15455702042'),('P5191','15446138127')]
    for filename in ('artifact.zip','receipt.json')}
BRANCH = 'codex/stage1-train-20261201'
CANDIDATES = '.github/evidence/mutations/candidates/'
OUT = Path(os.environ['RUNNER_TEMP']) / 'train-proof'
OUT.mkdir()
runner_file = 'tests/test_unittest_runner.py'
bridge_file = 'geometry-web/framing_template_bridge.inc'
markers = re.compile(rb'^<<<<<<< HEAD\r?\n(.*?)^=======\r?\n(.*?)^>>>>>>> [0-9a-f]{40}\r?\n', re.M | re.S)


def git(*args):
    return subprocess.check_output(['git','-c','core.quotepath=false',*args])


def show(*args):
    return git(*args).decode('utf-8').strip()


def run_log(args, path, check=True):
    proc = subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    path.write_bytes(proc.stdout)
    print(path.name,proc.returncode,proc.stdout.decode(errors='replace')[-3000:],flush=True)
    if check: proc.check_returncode()
    return proc.returncode


def live_sources():
    refs = ['refs/heads/main',*(f'refs/pull/{n}/head' for n in SOURCES),f'refs/heads/{BRANCH}']
    current = {ref:sha for sha,ref in (ln.split() for ln in show('ls-remote','origin',*refs).splitlines())}
    assert current == dict(zip(refs[:-1],[MAIN,*SOURCES.values()])), ('TRAIN_REF_DRIFT_OR_EXISTS',current)


def candidates(ref):
    return {p.split(b'\t',1)[1]:p.split(b'\t',1)[0] for p in git('ls-tree','-r','-z',ref,'--',CANDIDATES).split(b'\0') if p}


def named_assertions(raw):
    fn = next(n for n in ast.walk(ast.parse(raw)) if isinstance(n,ast.FunctionDef) and n.name=='test_workspace_historical_budget')
    return {ast.dump(n) for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr.startswith('assert')}


def native(left,right,n):
    add = {501:b'X1_ADDED_SUITES',521:b'U1_ADDED_SUITES',526:b'V1_ADDED_SUITES'}[n]
    if n==526 and left.startswith(b'U1_ADDED_ORDERS = {') and right.startswith(b'V1_ADDED_ORDERS = {'):
        assert left.rstrip().endswith(b'U1_ADDED_SUITES = frozenset(U1_ADDED_ORDERS)') and right.rstrip().endswith(b'V1_ADDED_SUITES = frozenset(V1_ADDED_ORDERS)')
        return left+b'\n'+right
    expression = re.compile(rb'^        fragment_additions = \(([A-Z0-9_ |\r\n]+)\)\r?\n',re.M)
    left_match,right_match = expression.search(left),expression.search(right)
    assert left_match and right_match,(left,right)
    terms = lambda m: [x.strip() for x in m[1].split(b'|')]
    assert set(terms(right_match))-set(terms(left_match))=={add} and len(terms(left_match))==len(set(terms(left_match)))
    assert not right[:right_match.start()].strip(),right
    tail = right[right_match.end():]
    if tail.strip():
        assert b'    self.assertFalse(' in tail and add.split(b'_')[0]+b'_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS' in tail,tail
    return left[:left_match.end(1)] + b' | ' + add + left[left_match.end(1):] + tail


def backlog(left,right):
    assert b'issue #461 R1' in left and b'W1' in left and b'Z7' in right and b'flat-ceiling/7' in right
    sep = b'\r\n' if b'\r\n' in left else b'\n'
    return left.rstrip(b'\r\n')+sep+sep+right


def bridge(left,right):
    if b'X1_REUSE_CHAIN' in left:
        assert b'full candidate exceeds existing World member/guide capacity' in left and b'c->failure_code="CAPACITY"' in right
        assert left.splitlines()[-1].strip()==b'if(!c->reuse){ /* X1_REUSE_CHAIN: retain authored R02 definitions and IDs. */'
        return right+left.splitlines(keepends=True)[-1]
    assert left.splitlines()[0].strip()==b'}' and b'D6a accepts references' in left and b'ok=framing_template_line(w,text);' in left
    assert right.strip()==b'if(!(ok=framing_template_marks(w,c)))goto done;'
    return left.splitlines(keepends=True)[0]+right


def resolve(n,f):
    if f==runner_file and n in (501,521,526): handler=lambda a,b:native(a,b,n)
    elif f=='BACKLOG.md' and n==501: handler=backlog
    elif f==bridge_file and n==526: handler=bridge
    else: raise ValueError(f'UNEXPECTED_TRAIN_CONFLICT #{n} {f}')
    path=Path(f)
    merged,count=markers.subn(lambda m:handler(*m.groups()),path.read_bytes())
    assert count==(2 if f==bridge_file or (f==runner_file and n==526) else 1) and b'<<<<<<<' not in merged and b'>>>>>>>' not in merged,(f,count)
    if f==runner_file:
        for side in (2,3):
            missing=named_assertions(git('show',f':{side}:{f}'))-named_assertions(merged)
            assert not missing,('ASSERTIONS_LOST',missing)
    path.write_bytes(merged)
    git('add','--',f)


def merge(n,head,migrate):
    dst=OUT/str(n)
    dst.mkdir()
    previous=show('rev-parse','HEAD')
    git('switch','--detach',head)
    run_log([sys.executable,'-B',str(migrate),'migrate','--root','.'],dst/'migrate.log')
    assert not show('status','--porcelain'),('MIGRATE_REQUIRED_BEFORE_MERGING',n,show('status','--porcelain'))
    git('switch',BRANCH)
    assert show('rev-parse','HEAD')==previous
    left,right=candidates(previous),candidates(head)
    assert all(left[p]==right[p] for p in left.keys()&right.keys()), 'CANDIDATE_IDENTITY_REFUSED'
    rc=run_log(['git','merge','--no-ff','--no-commit',head],dst/'merge.log',False)
    files=show('diff','--diff-filter=U','--name-only').splitlines()
    assert (rc==1 and files) or (rc==0 and not files),(rc,files)
    print('CONFLICTS',n,files,flush=True)
    for f in files:
        out_path=dst/'conflicts'/f
        out_path.parent.mkdir(parents=True,exist_ok=True)
        out_path.write_bytes(Path(f).read_bytes())
        for i in range(1,4):
            raw=subprocess.run(['git','show',f':{i}:{f}'],capture_output=True)
            if raw.returncode==0: out_path.with_name(out_path.name+f'.stage{i}').write_bytes(raw.stdout)
    for f in files: resolve(n,f)
    assert not show('ls-files','-u')
    git('commit','-m',f'Merge phase-one PR #{n} into the integration train')
    result=show('rev-parse','HEAD')
    assert show('show','-s','--format=%P',result).split()==[previous,head]
    assert candidates(result)==left|right, 'CANDIDATE_UNION_MISMATCH'
    for side in (previous,head):
        run_log([sys.executable,'-B','.github/scripts/evidence_candidate_monotonic.py','--root','.','--base',side,'--head',result],dst/(side[:8]+'-candidate.log'))
    git('diff','--exit-code',MAIN,result,'--','公理層.md')
    data={'n':n,'parents':[previous,head],'sha':result,'tree':show('rev-parse','HEAD^{tree}'),'conflicts':files,'candidates':[len(left),len(right),len(candidates(result))]}
    (dst/'merge.json').write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(data),flush=True)
    return data


def main():
    live_sources()
    assert show('rev-parse','HEAD')==MAIN
    git('config','user.name','Codex')
    git('config','user.email','codex@users.noreply.github.com')
    git('switch','-c',BRANCH,MAIN)
    migrate=OUT.parent/'main-evidence_records.py'
    migrate.write_bytes(git('show',MAIN+':.github/scripts/evidence_records.py'))
    rows=[merge(n,h,migrate) for n,h in SOURCES.items()]
    result=rows[-1]['sha']
    paths=show('diff','--name-only',DIAG,result).splitlines()
    (OUT/'diagnostic-differences.txt').write_text('\n'.join(paths)+'\n')
    differences=[p for p in paths if (p.startswith('geometry-web/') or p.startswith('geometry-core/') or p=='current_geometry.c') and not (p.startswith('geometry-core/domain-decoupling/') or p in MEASURED_CANVAS_PATHS)]
    print('DIAGNOSTIC_APP_DIFFERENCES',differences,flush=True)
    assert not differences,('INSPECT_DIAGNOSTIC_APP_DIFFERENCES',differences)
    for p in set(paths)&MEASURED_CANVAS_PATHS:
        author=SOURCES[512] if '5121' in p else SOURCES[521]
        assert git('ls-tree',result,'--',p)==git('ls-tree',author,'--',p),('TRAIN_IMPORTED_CANVAS_RECEIPT_BYTES',p)
    assert show('rev-parse',result+':geometry-core/kernel')=='338958e3eb030c9fbd6fd0d29ab7ddd6d404cdf0'
    assert show('rev-parse',result+':'+bridge_file)=='a257f7a6ba6ece8af7dfb0629bf4c697fd925c1c'
    assert show('rev-parse',DIAG+':'+bridge_file)==show('rev-parse',result+':'+bridge_file)
    budget_rc=run_log([sys.executable,'-B','tests/test_unittest_runner.py','NativeShardCoverage.test_workspace_historical_budget'],OUT/'historical-budget.log',False)
    (OUT/'historical-budget.exit').write_text(f'{budget_rc}\n')
    live_sources()
    assert not show('status','--porcelain')
    git('push','origin','HEAD:refs/heads/'+BRANCH)
    assert show('ls-remote','origin','refs/heads/'+BRANCH).split()[0]==result
    print('TRAIN_PUSH_VERIFIED',result,flush=True)


if __name__=='__main__': main()
