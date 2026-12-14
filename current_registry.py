"""Read-only runner validation. Join only selected #598 registry inputs in the disposable checkout."""
from pathlib import Path
import json,os,subprocess as sp,sys
here=Path(__file__).resolve().parent
out=Path(os.environ['OUT'])
cfg=json.loads((here/'inputs.json').read_bytes())
def git(*args):
    return sp.check_output(['git',*args]).decode().strip()
def inventory(label):
    n,c=out/(label+'-native.txt'),out/(label+'-canvas.txt')
    sp.run([sys.executable,'-I',str(here/'inventory.py'),'.',str(n)],check=True)
    sp.run(['node',str(here/'inventory.cjs'),'.',str(c)],check=True)
    names=n.read_text().split()
    sections=c.read_text().split()
    print('INVENTORY',label,len(names),len(sections),flush=True)
    return set(names),set(sections)
assert git('rev-parse','HEAD')==cfg['product']
assert not git('status','--porcelain')
before,sections=inventory('exact')
assert before==set(cfg['native']),sorted(before.symmetric_difference(cfg['native']))
assert sections==set(cfg['canvas']),sorted(sections.symmetric_difference(cfg['canvas']))
# #598 owns the rest. Test the registry combination without publishing or changing that PR.
base,source=cfg['common'],cfg['other']
assert git('rev-parse',base+'^{commit}')==base and git('rev-parse',source+'^{commit}')==source
paths=git('diff','--name-only','--no-renames',base,source,'--','tests/native-costs.d','tests/registry-evidence/native','tests/suites.d',
          'tests/test_derived_host_presentation.js','tests/test_framing_template.py','geometry-web/canvas-registry/costs',
          'geometry-web/cdp_sections.d','geometry-web/canvas_sections','geometry-web/cdp_test.js').splitlines()
changed=set(git('diff','--name-only','--no-renames',base,'HEAD').splitlines())
taken=[]
for path in paths:
    if path in cfg['retain']:continue
    if path.startswith('geometry-web/canvas-registry/costs/') and path.split('/')[3] in ('P2052','P2055','P20551'):continue
    assert path not in changed,path
    taken.append(path)
assert sorted(taken)==sorted(cfg['take'])
sp.run(['git','restore','--source='+source,'--staged','--worktree','--',*taken],check=True)
assert set(git('diff','--cached','--name-only','--no-renames').splitlines())==set(taken)
assert not git('diff','--name-only',source,'--',*taken)
(out/'registry-sources.txt').write_text('\n'.join(sorted(taken))+'\n')
after,left=inventory('joint')
assert not after and not left,(after,left)
sys.path.insert(0,str(Path('tests').resolve()))
import native_registry as nr
rows=nr.load_registry(Path.cwd())
costs=nr.timing_profile(Path.cwd())
assert rows and costs['profiles'] and all(set(m)=={r['name'] for r in rows} for m in costs['profiles'])
print('JOINT_NATIVE_ACCEPTED',len(rows),'PROFILES',len(costs['profiles']),flush=True)
sp.run(['node','geometry-web/canvas_registry.js','check'],check=True)
print('JOINT_CANVAS_ACCEPTED',flush=True)
