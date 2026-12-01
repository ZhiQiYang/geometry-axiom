import os
import sys
import json
import subprocess
from pathlib import Path

def git(*args, check=True):
    return subprocess.run(['git', '-c', 'core.quotepath=false', *args], check=check, capture_output=True)

def sh(*args):
    return git(*args).stdout.decode().strip()

def tree(ref, path):
    raw = git('ls-tree','-r','-z',ref, '--', path).stdout
    return {p.split(b'\t',1)[1]:p.split(b'\t',1)[0] for p in raw.split(b'\0') if p}

pr, head, target, main = sys.argv[1:]
out = Path(os.environ['RUNNER_TEMP']) / 'merge-audit'
out.mkdir()
stage = Path(os.environ['RUNNER_TEMP']) / 'main-evidence-records.py'
stage.write_bytes(git('show', main + ':.github/scripts/evidence_records.py').stdout)
git('switch', '-c', 'codex-stage1-integration-result', head)
git('config','user.email','codex@users.noreply.github.com')
git('config','user.name','Codex')
git('config','core.hooksPath','/dev/null')
assert sh('rev-parse', 'HEAD') == head
git('merge-base','--is-ancestor',main,target)
candidate_dir = '.github/evidence/mutations/candidates/'
selector_dir = '.github/evidence/mutations/refs/'
base = sh('merge-base',head,target)
a = tree(head,candidate_dir)
b = tree(target,candidate_dir)
assert all(a[p] == b[p] for p in a.keys() & b.keys()), 'IMMUTABLE_CANDIDATE_COLLISION'
info = {'pr':pr,'head':head,'target':target,'main':main,'base':base,'selector_delta_head':len(sh('diff','--name-only',base,head,'--',selector_dir).splitlines()),'selector_delta_target':len(sh('diff','--name-only',base,target,'--',selector_dir).splitlines()),'head_candidates':len(a),'target_candidates':len(b),'shared_candidates':len(a.keys() & b.keys())}
migration = subprocess.run([sys.executable,'-B',str(stage),'migrate','--root','.'],capture_output=True)
(out / 'migration.log').write_bytes(migration.stdout + migration.stderr)
if migration.returncode != 0:
    sys.exit('migration failed: ' + migration.stderr.decode()[-1600:])
changes=sh('status','--porcelain','--untracked-files=all').splitlines()
assert all(r[3:].startswith('.github/evidence/mutations/') for r in changes),changes
if changes:
    git('add','--','.github/evidence/mutations')
    git('commit','-m','Migrate legacy evidence selectors before integrating the current main')
info['migrated_files']=len(changes)
info['migrated_head']=sh('rev-parse','HEAD')
merge = git('merge','--no-ff','--no-commit',target,check=False)
(out/'merge.log').write_bytes(merge.stdout + merge.stderr)
conf = sh('diff','--name-only','--diff-filter=U').splitlines()
info['conflicts']=conf
for f in conf:
    path=out/'conflicts'/f
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(Path(f).read_bytes())
    for i in (1,2,3):
        r=git('show',f':{i}:{f}',check=False)
        if r.returncode==0: (path.with_name(path.name+f'.stage{i}')).write_bytes(r.stdout)
(out/'summary.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
print(json.dumps(info,ensure_ascii=False))
if conf:
    if any(f.startswith('.github/evidence/') for f in conf): sys.exit('evidence conflict: inspect migration; never use ours/theirs')
    if os.environ['MODE']=='audit': sys.exit(0)
    import runpy
    runpy.run_path(str(Path(os.environ['RUNNER_TEMP']) / 'resolve.py'))['resolve'](pr, conf)
    assert sh('diff','--name-only','--diff-filter=U') == ''
    guard = Path('tests/test_unittest_runner.py')
    source = guard.read_bytes()
    suite = b'X1_ADDED_SUITES' if pr == '501' else b'U1_ADDED_SUITES'
    pattern = b' | ' + suite + b')'
    assert source.count(pattern) == 1
    command = [sys.executable,'-B',str(guard),'NativeShardCoverage.test_workspace_historical_budget']
    exits = []
    try:
        for step, data in [('normal',source),('withdrawal',source.replace(pattern,b')')),('restore',source)]:
            guard.write_bytes(data)
            test = subprocess.run(command,capture_output=True)
            log = test.stdout + test.stderr
            (out / ('r396-' + step + '.log')).write_bytes(log)
            exits.append(test.returncode)
            if step == 'withdrawal':
                assert b'AssertionError' in log and (b'R396_NEW_SUITES_HAVE_IND' in log or b'U1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING' in log or b'X1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING' in log), log[-2400:]
            else:
                assert test.returncode == 0, log[-2400:]
    finally:
        guard.write_bytes(source)
    assert exits == [0,1,0], exits
    assert not sh('diff','--name-only')
    info['r396_exits'] = exits
    (out/'summary.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if merge.returncode and not conf: sys.exit(merge.returncode)
if sh('rev-parse','HEAD') == target or git('merge-base','--is-ancestor',target,'HEAD',check=False).returncode==0:
    sys.exit(0)
git('commit','-m','Merge current main into phase-one PR ' + pr)
result=sh('rev-parse','HEAD')
git('diff','--exit-code',main,result,'--','公理層.md')
for src in (head,target):
    orig=tree(src,candidate_dir)
    end=tree(result,candidate_dir)
    assert all(end.get(p)==ent for p,ent in orig.items())
assert tree(result,candidate_dir).keys()==(a.keys() | b.keys()) or changes
(out/'result.txt').write_text(sh('log','-1','--format=%H %T %P')+'\n',encoding='ascii')
git('bundle','create',str(out/'result.bundle'),'^'+head,'^'+target,'refs/heads/codex-stage1-integration-result')
git('bundle','verify',str(out/'result.bundle'))

