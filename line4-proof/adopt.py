
import base64, gzip, io, json, math, os, sys, zipfile
from pathlib import Path
sys.path.insert(0,str(Path('tests').resolve()))
from native_registry import import_ci_cost
inputs=json.loads(gzip.decompress(base64.b64decode(Path('../supervisor/line4-proof/origins.b64').read_text(),validate=True)))
def fetch(endpoint):
    return base64.b64decode(inputs['originals'][endpoint],validate=True)
for name,run,job,art in inputs['rows']:
    with zipfile.ZipFile(io.BytesIO(fetch(f'/actions/artifacts/{art}/zip'))) as archive:
        report=json.loads(archive.read('report.json'))
    row,=report['rows']
    assert row['name']==name
    upper=1000*(math.ceil(row['seconds'])+1)
    paths=import_ci_cost('.',Path(os.environ['RUNNER_TEMP'])/'out',name=name,run_id=run,job_id=job,artifact_id=art,
                         member='report.json',planning_upper_ms=upper,fetch=fetch)
    print(name,row['total'],row['seconds'],upper,paths)
