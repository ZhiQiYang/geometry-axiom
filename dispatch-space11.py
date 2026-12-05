"""在合流後的實際遠端 main，執行第 11 項兩寬副本與材料返回八項走查。"""
import argparse
import base64
import json
import re
import subprocess

repo='ZhiQiYang/geometry-axiom'
witness='463c247317a3173d22c54d3f6abf39c23b3f4e87'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--main',action='store_true',required=True)
parser.add_argument('--plan',action='store_true',help='只讀 main 與合流狀態，顯示候選，不派送')
parser.add_argument('--attempt',type=int,default=1,help='明確重跑整輪時用不同的正整數')
args=parser.parse_args();assert args.attempt>0

def api(path,body=None):
    command=['gh','api','repos/'+repo+'/'+path]
    if body is not None:command+=['--method','POST','--input','-']
    return json.loads(subprocess.check_output(command,input=json.dumps(body).encode() if body is not None else None))
def main_sha():return api('git/ref/heads/main')['object']['sha']

main=main_sha();assert re.fullmatch('[a-f0-9]{40}',main)
merge=api('pulls/560');print('main',main,'#560',merge['merged_at'],'載具',witness)
if args.plan:quit()
if not merge['merged_at']:raise SystemExit('#560 尚未合流，未派送。')
joined=merge['merge_commit_sha'];assert api('compare/'+joined+'...'+main)['merge_base_commit']['sha']==joined
seam=api('pulls/562')
seam_landed=bool(seam['merged_at'] and api('compare/'+seam['merge_commit_sha']+'...'+main)['merge_base_commit']['sha']==seam['merge_commit_sha'])
if not seam_landed:
    # The dedicated H4 integration can also take the tested patch by cherry-pick.
    read=lambda path:base64.b64decode(api('contents/'+path+'?ref='+main)['content']).decode()
    product=read('geometry-web/panel-fill-workspace.js');tests=read('tests/test_pf5_space_face.js')
    if not all(value in product for value in ['spaceFace:s.spaceFace?clone(s.spaceFace):null','bookmark.spaceFace?{spaceFace:bookmark.spaceFace}:{}']) or 'SPACE11_CHANGED_NATIVE_COPY_CANNOT_RESUME' not in tests:
        raise SystemExit('目前 main 尚無第 11 項返回修正的合流紀錄或已驗 T/P 原件，未派送。')
ref='codex/line4-space11-main-'+main[:12]+'-'+witness[:8]+'-'+str(args.attempt)
prior=api('git/matching-refs/heads/'+ref)
match=[r for r in prior if r['ref']=='refs/heads/'+ref]
if match:
    print('此輪已派送，載具',match[0]['object']['sha']);quit()
metadata=api('contents/.github/workflows/witness.yml?ref='+witness)
wf=base64.b64decode(metadata['content']).decode()
wf=wf.split('\n  originals:',1)[0]
wf=re.sub(r'(?m)^    branches: \[.*\]$', '    branches: ['+ref+']',wf,count=1)
i=wf.index('        include:');j=wf.index('    steps:',i)
wf=wf[:i]+'        include:\n'+''.join(f'          - {{width: {w}, target: {{group: space11-seam, mode: after, sha: {main}}}}}\n' for w in (1400,390))+wf[j:]
assert wf.count(main)==2 and 'contents: read' in wf and '  originals:' not in wf
tree=api('git/trees',{'base_tree':api('git/commits/'+witness)['tree']['sha'],'tree':[{'path':'.github/workflows/witness.yml','type':'blob','mode':'100644','content':wf}]})['sha']
commit=api('git/commits',{'tree':tree,'parents':[witness],'message':'Walk the saved ceiling source identity on the merged main at both widths'})['sha']
assert main_sha()==main,'準備期間 main 已前進，請重新執行以取得新 SHA'
assert api('git/refs',{'ref':'refs/heads/'+ref,'sha':commit})['object']['sha']==commit
print('已派送',ref,commit,'受測 main',main)
