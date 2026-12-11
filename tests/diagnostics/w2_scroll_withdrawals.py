"""W2 source-cascade withdrawal; Chromium remains a separate unrun judge.

Only the named Node assertion counts. Missing anchors, syntax/setup errors,
timeouts or unrelated failures are not a kill. Never writes formal receipts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
PRODUCT=ROOT/'geometry-web/workspace-height-dialogs.css'
JUDGE=ROOT/'tests/test_w2_mobile_scroll_contract.js'
ANCHOR='    overscroll-behavior-y: auto;'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    output=parser.parse_args().out.resolve();output.mkdir(parents=True,exist_ok=True)
    original=PRODUCT.read_bytes()
    def run(label,target):
        command=['node','--test','--test-reporter=tap',str(JUDGE)]
        try:
            result=subprocess.run(command,cwd=ROOT,env={**os.environ,'GEOMETRY_W2_HEIGHT_CSS':str(target)},capture_output=True,timeout=45)
            code,stdout,stderr=result.returncode,result.stdout,result.stderr
        except subprocess.TimeoutExpired:
            code,stdout,stderr='timeout',b'',b'Node exceeded unchanged 45 s diagnostic bound\n'
        (output/(label+'.stdout')).write_bytes(stdout);(output/(label+'.stderr')).write_bytes(stderr)
        return {'exit':code,'command':command,'sourceSha256':hashlib.sha256(target.read_bytes()).hexdigest()},(stdout+stderr).decode('utf-8','replace')
    baseline,green=run('baseline',PRODUCT)
    source=original.decode('utf-8');anchors=source.count(ANCHOR)
    result={'kind':'author-local-withdrawal-not-ci-receipt','name':'W2_MOBILE_VERTICAL_CHAIN','anchorCount':anchors,'baseline':baseline,'browser':'未驗'}
    ok=anchors==1 and baseline['exit']==0 and '# pass 7' in green and '# fail 0' in green
    if ok:
        with tempfile.TemporaryDirectory(prefix='w2-withdrawal-') as directory:
            mutant=Path(directory)/PRODUCT.name;mutant.write_text(source.replace(ANCHOR,''),encoding='utf-8',newline='\n')
            withdrawal,red=run('W2_MOBILE_VERTICAL_CHAIN',mutant)
        restored,restored_log=run('restored',PRODUCT)
        failures=re.findall(r'^not ok \d+ - ([^\n]+)\n(  ---\n.*?^  \.\.\.)',red,re.M|re.S)
        named=len(failures)==1 and failures[0][0]=='W2 mobile dock passes vertical gestures to the settings scroll owner'
        body=failures[0][1] if named else ''
        error=re.search(r'^  error: [^\n]*(?:\n    [^\n]*)*',body,re.M)
        killed=withdrawal['exit']==1 and named and error and 'W2_MOBILE_VERTICAL_CHAIN' in error.group(0) and "  code: 'ERR_ASSERTION'" in body and "  name: 'AssertionError'" in body
        ok=bool(killed) and restored['exit']==0 and '# pass 7' in restored_log and '# fail 0' in restored_log
        result.update(withdrawal=withdrawal,restored=restored,exitSequence=[baseline['exit'],withdrawal['exit'],restored['exit']])
    result['checkoutUnchanged']=PRODUCT.read_bytes()==original;result['ok']=bool(ok and result['checkoutUnchanged'])
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(result,ensure_ascii=False));return 0 if result['ok'] else 1


if __name__=='__main__':raise SystemExit(main())
