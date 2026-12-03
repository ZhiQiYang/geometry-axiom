import json
import os
from pathlib import Path
import sys

stage=os.environ['P78_STAGE']
out=Path(os.environ['RUNNER_TEMP'])/'p78-output'
stdout=(out/'stdout.log').read_text()
stderr=(out/'stderr.log').read_text()
code=int((out/'exit').read_text())
def record(prefix):
    return [json.loads(line[len(prefix):]) for line in stdout.splitlines() if line.startswith(prefix)]
result,=record('CDP_RESULT ')
observation,=record('P78_OBSERVED_STATE ')
assert observation['workspace'] and observation['name'] and observation['drafts']==0,observation
if stage=='original':
    assert code==1 and result['sections'].get('P78')==19,(code,result['sections'])
    assert observation['outcome']=='timeout' and not observation['visiblePreview'] and observation['error']
    assert '目前網格草稿已變更，請重新開啟。' in observation['status'],observation
    assert "!!document.querySelector('.reference-impact[open]')" in stdout+stderr
else:
    assert code==0 and result['completed'] and result['failedAssertions']==0 and result['sections']['P78']==23,result
    assert observation['outcome']=='preview' and observation['visiblePreview'] and not observation['error']
    assert 'P78 確認只建立網格來源，不建立邊界、配置或角材 ✓' in stdout
    assert 'P78 試擺流程沒有 JavaScript 例外 ✓' in stdout
report={'product':os.environ['P78_HEAD'],'stage':stage,'exit':code,'P78':result['sections']['P78'],
        'observed':observation,'completed':result['completed'],'failedAssertions':result['failedAssertions']}
(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)
