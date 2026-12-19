from pathlib import Path
import hashlib,importlib.util,json,sys
root=Path('/home/agent/r15-evidence-adoption-20261209')
base=Path('/home/agent/r15-evidence-adoption-logs/aggregate')
spec=importlib.util.spec_from_file_location('r15_original_summary',root/'.github/scripts/evidence_records.py')
module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
raw=(base/'unpacked/summary.json').read_bytes()
summary=module._json(raw)
membership=module._summary(summary)
run=json.loads((base/'run.json').read_text())
artifact=json.loads((base/'artifact.json').read_text())
jobs=json.loads((base/'jobs.json').read_text())
verify=next(j for j in jobs['jobs'] if j['id']==147390704913)
assert run['id']==48034578420 and run['status']=='completed' and run['conclusion']=='success'
assert run['head_sha']==summary['head']=='725ba1c7621fae67cf10c535ff1550dba11ad5fa'
assert run['path']=='.github/workflows/mutation-evidence.yml'
assert verify['conclusion']=='success' and verify['run_id']==run['id'] and verify['head_sha']==run['head_sha']
assert artifact['workflow_run']['id']==run['id'] and artifact['workflow_run']['head_sha']==run['head_sha']
assert {s['run_id'] for s in summary['shards']}=={str(run['id'])}
assert {s['run_attempt'] for s in summary['shards']}=={str(run['run_attempt'])}
ledger=(base/'unpacked/mutants_results.json').read_bytes()
assert hashlib.sha256(ledger).hexdigest()==summary['ledger_sha256']
result={'original_summary_validator':'evidence_records._summary','source_head':summary['head'],'run_id':run['id'],'run_attempt':run['run_attempt'],'artifact_id':artifact['id'],'verify_job_id':verify['id'],'table_size':summary['table_size'],'active':summary['active'],'counts':summary['counts'],'full_table_strict_exit':summary['full_table_strict_exit'],'binary_bytes_verified':summary['binary_bytes_verified'],'summary_sha256':hashlib.sha256(raw).hexdigest(),'ledger_sha256':summary['ledger_sha256'],'ledger_bytes':len(ledger),'shards':{s['shard']:len(s['ids']) for s in summary['shards']},'source_run_artifact_job_match':True}
(base/'summary-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
