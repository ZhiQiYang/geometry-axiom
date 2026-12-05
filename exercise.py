"""Run actual P5341 on the fixed, withdrawn and restored application in a hosted checkout."""
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
SUPERVISOR = Path(__file__).resolve().parent
PLAN = json.loads((SUPERVISOR / "plan.json").read_bytes())
OUT = Path(os.environ["RUNNER_TEMP"]) / "withdrawal-raw"
OUT.mkdir()
PORT = 18839
APP = "geometry-web/app.js"
CUT = "geometry-web/cutting-workspace.js"
SUITE = "geometry-web/canvas_sections/P5341.js"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def blob_id(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def git(*args):
    return subprocess.check_output(["git", *args])

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def snapshot():
    return {p: digest(Path(p).read_bytes()) for p in PLAN["pins"]}

def start_phase(label):
    directory = OUT / label
    directory.mkdir()
    env = dict(os.environ, GEOMETRY_FEEDBACK_DIR=tempfile.mkdtemp(prefix="geometry-p5341-"+label+"-"),
               GEOMETRY_TEST_URL=f"http://127.0.0.1:{PORT}/", GEOMETRY_CANVAS_MODULE_ONLY="1",
               GEOMETRY_CANVAS_MODULE="P5341", GEOMETRY_CHROME="/usr/bin/google-chrome",
               GEOMETRY_CHROME_FLAGS="--no-sandbox", PYTHONDONTWRITEBYTECODE="1")
    save(directory/"source-before.json", snapshot())
    with (directory/"server.log").open("wb") as log:
        server = subprocess.Popen([sys.executable,"-Bu","geometry-web/start_local.py","--port",str(PORT)],
                                  env=env, stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for attempt in range(55):
                if server.poll() is not None:
                    raise RuntimeError(f"isolated service stopped before {label}")
                probe = subprocess.run([sys.executable,"-B","geometry-web/runtime_version.py","--probe",str(PORT)],env=env,capture_output=True)
                if probe.returncode == 0:
                    break
                time.sleep(1)
            else:
                raise RuntimeError(f"isolated service did not pass runtime probe for {label}")
            (directory/"runtime.json").write_bytes(probe.stdout)
            version = json.loads(probe.stdout)
            assert version["fresh"] is True,version
            serving={}
            for p in (APP, CUT):
                with urllib.request.urlopen(env["GEOMETRY_TEST_URL"]+Path(p).name,timeout=15) as response:
                    serving[p] = digest(response.read())
                assert serving[p] == digest(Path(p).read_bytes()), p
            save(directory/"served-source.json",serving)
            cmd = ["node","geometry-web/cdp_test.js"]
            with (directory/"stdout.log").open("wb") as stdout, (directory/"stderr.log").open("wb") as stderr:
                run = subprocess.run(cmd,env=env,stdout=stdout,stderr=stderr,timeout=420)
        finally:
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGTERM)
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(server.pid,signal.SIGKILL)
                    server.wait(timeout=6)
    lines=(directory/"stdout.log").read_text(encoding="utf-8").splitlines()
    parsed=[json.loads(line.removeprefix("CDP_RESULT ")) for line in lines if line.startswith("CDP_RESULT ")]
    assert len(parsed)==1,(label,"complete CDP_RESULT required")
    cdp=parsed[0]
    marks=[]
    for line in lines:
        m=re.match(r"^P5341 (.+?) (✓|✗)(?: |$)",line)
        if m:
            marks.append(dict(name=m[1],passed=m[2]=="✓"))
    report=dict(label=label,exit=run.returncode,cdp=cdp,marks=marks,served=serving,source=snapshot())
    save(directory/"phase.json",report)
    assert cdp["unexpectedBrowserExceptions"]==0 and cdp["sectionOrder"]==["P5341"],(label,cdp)
    assert cdp["firstTransportFailure"] is None and cdp["firstNetworkFailure"] is None,(label,cdp)
    assert cdp["apiTransportFailures"]==[] and cdp["apiTransportTraceComplete"] is True,(label,cdp)
    print(label,"exit",run.returncode,"passes",cdp["passedAssertions"],"fail",cdp["failedAssertions"],"fatal",str(cdp.get("fatal"))[:160],flush=True)
    return report

def green(row):
    cdp=row["cdp"];checks=row["marks"]
    assert row["exit"]==0 and cdp["completed"] and not cdp.get("fatal")
    assert checks and all(x["passed"] for x in checks) and len(checks)==len({x["name"] for x in checks})
    assert cdp["sections"]=={"P5341":len(checks)} and cdp["passedAssertions"]==len(checks) and cdp["failedAssertions"]==0
    assert all(any(x["name"]==wanted for x in checks) for wanted in ("V533_BOM_CSV_NAME 1400","V533_BOM_CSV_NAME 390","V533_PURCHASE_RESULT_IN_VIEW_390","G2_F1_NO_BROWSER_EXCEPTIONS"))
    return [x["name"] for x in checks]

def red(row,marker,baseline):
    cdp=row["cdp"];checks=row["marks"]
    pos=baseline.index(marker)
    assert [x["name"] for x in checks]==baseline[:pos+1],(marker,checks)
    assert all(x["passed"] for x in checks[:pos]) and not checks[pos]["passed"]
    assert row["exit"]==1 and cdp["completed"] is False and cdp["failedAssertions"]==1
    assert cdp["sections"]=={"P5341":pos} and cdp["sectionsFailed"]=={"P5341":1} and cdp["passedAssertions"]==pos,(pos,cdp)
    assert ("assertion failed: "+marker) in cdp["fatal"],cdp["fatal"]

def adjudicate_scope(case, baseline):
    proof=PLAN["officialScopeTest"]
    raw=(SUPERVISOR/"scope-stdout.log").read_bytes()
    assert digest(raw)==proof["stdoutSha256"] and proof["test"]==PLAN["test"]
    lines=raw.decode().splitlines()
    result,=[json.loads(s.removeprefix("CDP_RESULT ")) for s in lines if s.startswith("CDP_RESULT ")]
    marks=[dict(name=m[1],passed=m[2]=="✓") for line in lines if (m:=re.match(r"^P5341 (.+?) (✓|✗)(?: |$)",line))]
    red(dict(cdp=result,exit=proof["exit"],marks=marks),case["marker"],baseline)
    assert result["unexpectedBrowserExceptions"]==0 and result["sectionOrder"]==["P5341"]
    assert case["afterGitBlob"]==proof["appGitBlob"]
    save(OUT/"scope-original.json",dict(source=proof,cdp=result,names=marks,match="Exact product source and complete assertion prefix"))

if __name__=="__main__":
    assert git("rev-parse","HEAD").decode().strip()==PLAN["product"] and git("diff","--quiet","HEAD")==b""
    for path,pins in PLAN["pins"].items():
        raw=Path(path).read_bytes()
        assert blob_id(raw)==pins["gitBlob"] and digest(raw)==pins["sha256"],path
    expected={p:v["sha256"] for p,v in PLAN["pins"].items()}
    save(OUT/"plan.json",PLAN)
    baseline=green(start_phase("fixed"))
    summary=dict(schema="h3-v533-ui-withdrawals/1",head=PLAN["product"],test=PLAN["test"],pins=PLAN["pins"],baseline=baseline,results=[],failures=[])
    summary["officialScopeTest"]=PLAN.get("officialScopeTest")
    for case in PLAN["cases"]:
        slug,marker,p=case["slug"],case["marker"],Path(case["path"])
        if slug=="action-scope" and PLAN.get("officialScopeTest"):
            adjudicate_scope(case,baseline)
            continue
        original=p.read_bytes()
        assert snapshot()==expected and git("diff","--quiet","HEAD")==b""
        mutated=original
        for old,new in case["replacements"]:
            assert mutated.count(old.encode())==1,(slug,old)
            mutated=mutated.replace(old.encode(),new.encode())
        assert digest(mutated)==case["afterSha256"] and blob_id(mutated)==case["afterGitBlob"]
        try:
            p.write_bytes(mutated)
            assert git("diff","--name-only","HEAD").decode().splitlines()==[p.as_posix()]
            (OUT/(slug+".patch")).write_bytes(git("diff","--no-ext-diff","HEAD","--",p.as_posix()))
            result=start_phase("withdraw-"+slug)
            red(result,marker,baseline)
        except Exception as exc:
            summary["failures"].append(dict(slug=slug,error=repr(exc),phase="withdraw"))
        finally:
            p.write_bytes(original)
            assert snapshot()==expected and git("diff","--quiet","HEAD")==b""
        restored=start_phase("restore-"+slug)
        assert green(restored)==baseline
        summary["results"].append(dict(slug=slug,expected=marker,original=case["beforeSha256"],withdrawn=case["afterSha256"],restored=digest(p.read_bytes()),clean=True))
        save(OUT/"receipt.json",summary)
    assert not summary["failures"],summary["failures"]
    summary["complete"]=True
    save(OUT/"receipt.json",summary)
