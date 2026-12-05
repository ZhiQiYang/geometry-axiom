from pathlib import Path
import hashlib, json, os, re, subprocess, urllib.request
root=Path('product')
out=Path('out');out.mkdir(exist_ok=True)
app=root/'geometry-web/app.js'
test=root/'tests/test_source_schedule_app.js'
original=app.read_bytes()
updated=test.read_bytes()
parent='5217840bbf8ab3efab2ebfd6245637bfaee55479'
old=urllib.request.urlopen('https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom/'+parent+'/tests/test_source_schedule_app.js',timeout=30).read()
def oid(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
assert oid(old)=='29afbbdc8631aacc5fec82884d9a84237824a93f'
assert oid(original)=='be472ee44686c22140b163464a0fe644183e7f35'
M1=(b'    } else if (!fe.skeleton.members.length) {\n      emptyGroup(', '    } else if (!fe.skeleton.members.length) {\n      emptyGroup("角材", "此承載面沒有直屬角材 · 設定並放置", "timber");\n'.encode())
M4='emptyGroup("角材", `面 ${e.bid} 的鋪排承載面上有 ${derivedCount} 支角材 · 前往角材`, "timber");'.encode()
assert original.count(M1[1])==1 and original.count(M4)==1
variants={'M1':original.replace(M1[1],b''),'M4':original.replace(M4,M4.replace(b'"timber"',b'"guide"'))}
named={'M1':'H3_G2_EMPTY_SOURCE_AND_SKELETON_SHOW_PLACEMENT_ACTION','M4':'H3_G2_DERIVED_ACTION_OPENS_TIMBER_TAB'}
results=[]
def execute(label,app_bytes,test_bytes,expect=None):
    app.write_bytes(app_bytes);test.write_bytes(test_bytes)
    cp=subprocess.run(['node','--test','--test-reporter=tap','tests/test_source_schedule_app.js'],cwd=root,capture_output=True)
    (out/(label+'.tap')).write_bytes(cp.stdout);(out/(label+'.stderr')).write_bytes(cp.stderr)
    tap=cp.stdout.decode()
    def count(k):return int(re.search(r'^# '+k+r' (\d+)$',tap,re.M)[1])
    assert (count('tests'),count('pass'),count('fail'),count('skipped'),cp.returncode)==((16,15,1,0,1) if expect else (16,16,0,0,0)),(label,tap[-3500:])
    if expect:assert re.search(r"^ +error: (?:\|-\n +|[\x27\x22]?)"+re.escape(expect),tap,re.M),(label,expect,tap)
    results.append(dict(label=label,app=oid(app_bytes),test=oid(test_bytes),exit=cp.returncode,passed=count('pass'),failed=count('fail'),expected=expect))
    print(label,cp.returncode,count('pass'),count('fail'),expect,flush=True)
try:
    execute('original',original,old)
    for mutant,source in variants.items():execute('original-'+mutant,source,old)
    execute('protected',original,updated)
    for mutant,source in variants.items():
        execute('protected-'+mutant,source,updated,named[mutant])
        execute('restored-'+mutant,original,updated)
finally:
    app.write_bytes(original);test.write_bytes(updated)
(out/'result.json').write_bytes((json.dumps(results,indent=2)+'\n').encode())
