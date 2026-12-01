"""Author-side A1 v4 navigation source withdrawals, never Chrome/formal ME.

Inputs are a dedicated applied T+P repo and an explicit JSON mutation plan.
Each run executes all 29 existing Node cases with the event reporter. Every
failed case must be an actual AssertionError with its own exact message first
line. Failure in another test, an unrelated assertion, transport errors,
skips, incomplete census, stderr, and timeouts are blocked rather than killed.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

MUTATION_PLAN = json.loads(r'''{
  "schema": "a1-v4-navigation-source-withdrawals/1",
  "mutations": [
    {
      "name": "R205D_NAV_OMIT_LESSON_CLOSE",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "if(lesson?.open){",
      "new": "if(false){",
      "failures": {
        "R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS": "R205D_PAN_LESSON_CLOSED_BEFORE_PRESS",
        "R205D_BROWSER_PAN_REJECTS_OBSCURED_CONTROL_AND_ALWAYS_RELEASES_CAPTURE": "R205D_PAN_REJECTS_UNDISMISSED_LESSON"
      }
    },
    {
      "name": "R205D_NAV_IGNORE_FAILED_CLOSE",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "if(closed!==true)throw",
      "new": "if(false)throw",
      "failures": {
        "R205D_BROWSER_PAN_REJECTS_OBSCURED_CONTROL_AND_ALWAYS_RELEASES_CAPTURE": "R205D_PAN_REJECTS_UNDISMISSED_LESSON"
      }
    },
    {
      "name": "R205D_NAV_SKIP_PRESS_RECHECK",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "if(!press?.clear)throw",
      "new": "if(false)throw",
      "failures": {
        "R205D_BROWSER_PAN_REJECTS_OBSCURED_CONTROL_AND_ALWAYS_RELEASES_CAPTURE": "R205D_PAN_RECHECK_BEFORE_PRESS"
      }
    },
    {
      "name": "R205D_NAV_ALLOW_INTERACTIVE_START",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "||hit.closest(${JSON.stringify(controls)})",
      "new": "",
      "failures": {
        "R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS": "R205D_PAN_SKIPS_INTERACTIVE_OR_OBSCURED_HIT"
      }
    },
    {
      "name": "R205D_NAV_ALLOW_NONCANVAS_START",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "!v.contains(hit)||",
      "new": "",
      "failures": {
        "R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS": "R205D_PAN_SKIPS_INTERACTIVE_OR_OBSCURED_HIT"
      }
    },
    {
      "name": "R205D_NAV_PRESS_LEFT_BUTTON",
      "path": "geometry-web/derived_host_workflow_test.js",
      "old": "button:'middle',buttons:4,clickCount:1",
      "new": "button:'left',buttons:1,clickCount:1",
      "failures": {
        "R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS": "R205D_PAN_TRUSTED_MIDDLE_BUTTON"
      },
      "sameSourceFaultAs": "R205D_PAN_USES_LEFT_BUTTON"
    }
  ]
}''')

EXPECTED_NAMES=(
 'R205D_CANVAS_HISTORICAL_TAIL_REALLY_REJECTS_UNPROJECTED_SECTION',
 'R205D_CANVAS_EXACT_PROJECTION_PRESERVES_EVERY_OLD_VALUE',
 'R205D_CANVAS_WRONG_COUNT_IS_REJECTED',
 'R205D_CANVAS_MISSING_DUPLICATE_OR_WRONG_OWNER_IS_REJECTED',
 'R205D_CANVAS_WRONG_NEIGHBORS_ARE_REJECTED',
 'R205D_CANVAS_TOTAL_DRIFT_IS_REJECTED',
 'R205D_NONRECTANGULAR_CARD_LABEL_AND_FOOTER',
 'R205D_EMPTY_CARD_AND_INSPECTOR_HAVE_NO_FAKE_SIZE',
 'R205D_ORDINARY_RECTANGLE_AND_TYPED_ID_STAY_COMPATIBLE',
 'R205D_CANVAS_MENU_NAMES_DERIVED_AND_ORDINARY_SEPARATELY',
 'R205D_CANVAS_MULTI_MENU_KEEPS_TYPED_VARIANT_NAMES',
 'R205D_VIEW_MENU_NAMES_DERIVED_HOST',
 'R205D_HIDDEN_ROOT_NAMES_DERIVED_HOST',
 'R205D_THREE_VIEW_PICK_AND_ARIA_KEEP_DERIVED_KIND',
 'R205D_OPEN_REJECTION_IS_NOT_RECTANGLE_AND_WRITES_NOTHING',
 'R205D_USAGE_NATIVE_SOURCE_NOT_RECOUNTED_BY_FRONTEND',
 'R205D_THREE_REAL_SLOTS_AND_CARD_REFERENCE_UNIT',
 'R205D_RELATIONS_DEDUP_TARGETS_WITHOUT_DEDUP_SLOTS',
 'R205D_USAGE_BUTTONS_USE_TYPED_NAVIGATION_TARGETS',
 'R205D_USAGE_NAVIGATION_BOUNDARY_IS_INSPECTOR_ONLY',
 'R205D_USAGE_NAVIGATION_PLACEMENT_IS_INSPECTOR_ONLY',
 'R205D_USAGE_NAVIGATION_SECTION-PROFILE',
 'R205D_USAGE_NAVIGATION_PROFILE-MEMBER',
 'R205D_USAGE_NAVIGATION_PROFILE-RUN',
 'R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS',
 'R205D_BROWSER_PAN_REJECTS_OBSCURED_CONTROL_AND_ALWAYS_RELEASES_CAPTURE',
 'R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS',
 'R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION',
 'R205D_PENDING_BROWSER_DECLARATION_REMAINS_OUTSIDE_FORMAL_ACCEPTANCE',
)
COMMAND=['node','--test','--test-reporter=./tests/diagnostics/derived_host_reporter.cjs',
         'tests/test_derived_host_presentation.js','tests/diagnostics/derived_host_canvas_contract.cjs']
INPUTS=['geometry-web/derived_host_workflow_test.js','tests/test_derived_host_presentation.js',
        'tests/diagnostics/derived_host_canvas_contract.cjs','tests/diagnostics/derived_host_reporter.cjs']

def identity(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),
            'gitBlob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()}

def judge(run,expected):
    tag='R205V4_EXACT_NODE_OUTCOME'
    assert run.stderr==b'',tag+': stderr'
    events=[json.loads(line) for line in run.stdout.decode('utf-8').splitlines()]
    rows=[r for r in events if r.get('type') in ('test:pass','test:fail')]
    assert len(rows)==len(EXPECTED_NAMES)==29,tag+': exact case count'
    assert sorted(r['name'] for r in rows)==sorted(EXPECTED_NAMES),tag+': exact case identities'
    assert all(r['nesting']==0 and not r['skip'] and not r['todo'] for r in rows),tag+': nesting/skip/todo'
    summaries=[r['data'] for r in events if r.get('type')=='test:summary']
    assert len(summaries)==1,tag+': one final summary'
    assert len(events)==30,tag+': unexpected event'
    failures={r['name']:r['error'] for r in rows if r['type']=='test:fail'}
    assert set(failures)==set(expected),tag+': wrong failing case identities '+repr(failures)
    for name,error in failures.items():
        assert error and error['name']=='AssertionError' and error['code']=='ERR_ASSERTION' and error['failureType']=='testCodeFailure',tag+': not AssertionError '+name
        assert error['message'].splitlines()[0]==expected[name],tag+': exact error.message first line '+name+' '+repr(error['message'])
    for row in rows:
        if row['type']=='test:pass':assert row['error'] is None,tag+': passing error'
    expected_counts={'tests':29,'passed':29-len(failures),'failed':len(failures),'cancelled':0,'skipped':0,'todo':0}
    assert all(summaries[0]['counts'].get(k)==v for k,v in expected_counts.items()),tag+': summary counts'
    assert summaries[0]['success'] is (not failures),tag+': summary success'
    assert run.returncode==(1 if failures else 0),tag+': exit'
    return {'count':29,'failures':failures,'summary':summaries[0]}

def execute(root,directory,phase,expected,identities):
    started=datetime.now(timezone.utc).isoformat();clock=time.monotonic()
    run=subprocess.run(COMMAND,cwd=root,capture_output=True,timeout=60)
    duration=time.monotonic()-clock
    for stream in ('stdout','stderr'):(directory/(phase+'.'+stream)).write_bytes(getattr(run,stream))
    record={'phase':phase,'command':COMMAND,'cwd':str(root),'startedUtc':started,'finishedUtc':datetime.now(timezone.utc).isoformat(),
            'durationSeconds':duration,'exit':run.returncode,'stdout':identity(run.stdout),'stderr':identity(run.stderr),'inputFiles':identities}
    (directory/(phase+'.command.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    record['outcome']=judge(run,expected)
    return record

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();root=args.repo.resolve()
    plan=MUTATION_PLAN;plan_data=(json.dumps(plan,ensure_ascii=False,indent=2)+'\n').encode()
    assert plan['schema']=='a1-v4-navigation-source-withdrawals/1'
    assert isinstance(plan['mutations'],list) and plan['mutations']
    assert len({m['name'] for m in plan['mutations']})==len(plan['mutations'])
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/'plan.json').write_bytes(plan_data)
    result={'schema':'a1-v4-navigation-author-evidence/1','formalME':False,'browserExecuted':False,'timeoutSeconds':60,
            'plan':identity(plan_data),'runner':identity(Path(__file__).read_bytes()),'expectedCaseNames':list(EXPECTED_NAMES),'mutations':[]}
    baseline_inputs={p:(root/p).read_bytes() for p in INPUTS}
    for mutation in plan['mutations']:
        name=mutation['name'];directory=args.out/name;directory.mkdir()
        target=(root/mutation['path']).resolve()
        assert target.is_relative_to(root) and mutation['path']=='geometry-web/derived_host_workflow_test.js','R205V4_SOURCE_SCOPE'
        original=target.read_bytes();old=mutation['old'].encode();new=mutation['new'].encode()
        assert old!=new and original.count(old)==1,'R205V4_EXACT_MUTATION_ANCHOR '+name
        changed=original.replace(old,new)
        (directory/'original.js').write_bytes(original);(directory/'withdrawn.js').write_bytes(changed)
        runs=[]
        try:
            for phase,data in [('baseline',original),('withdrawn',changed),('restored',original)]:
                target.write_bytes(data)
                for p,expected_bytes in baseline_inputs.items():
                    if p!=mutation['path']:assert (root/p).read_bytes()==expected_bytes,'R205V4_JUDGE_INPUT_CHANGED '+p
                identities={p:identity((root/p).read_bytes()) for p in INPUTS}
                runs.append(execute(root,directory,phase,mutation['failures'] if phase=='withdrawn' else {},identities))
        finally:target.write_bytes(original)
        assert target.read_bytes()==original,'R205V4_SOURCE_RESTORATION'
        exits=[r['exit'] for r in runs];assert exits==[0,1,0],'R205V4_EXACT_THREE_PHASE'
        result['mutations'].append({'name':name,'path':mutation['path'],'expectedFailures':mutation['failures'],'exits':exits,'sourceRestored':True,'runs':runs})
        (args.out/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(name+' 0/1/0 exact case/message census PASS',flush=True)
    result['allRestored']=all((root/p).read_bytes()==b for p,b in baseline_inputs.items())
    assert result['allRestored'],'R205V4_INPUT_RESTORATION'
    (args.out/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return 0

if __name__=='__main__':raise SystemExit(main())
