"""Exercise the original section before, after and through a real wheel withdrawal."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

tmp=Path(os.environ["RUNNER_TEMP"])
output=tmp/"inspector"
output.mkdir()
section=os.environ["GEOMETRY_CANVAS_MODULE"]
kind=os.environ["OBS_KIND"]
head=os.environ["CASE_HEAD"]
helper=Path("tests/diagnostics/source_face_inspector.cjs")
assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==head
run_head={"T":"5dfd1701201c24fcf968c812548658c09dadeda5","P":"e7203d0622b8b8c1b5cb1c20902b322e97f33718"}[kind]
assert run_head==head
observer=os.environ["GITHUB_WORKSPACE"]+"/supervisor/line4-proof/observe.cjs"
cases=["old"] if kind=="T" else ["fixed","withdraw-wheel","restore"]
expected_count={"P5191":37,"P5341":33}[section]
desktop_count={"P5191":15,"P5341":16}[section]
original=helper.read_bytes() if kind=="P" else None

def run_case(label,index):
    path=output/label;path.mkdir()
    original_hash=hashlib.sha256(helper.read_bytes()).hexdigest() if helper.exists() else None
    env=dict(os.environ,OBS_OUTPUT=str(path),GEOMETRY_CDP_PORT=str(9333+index),
             GEOMETRY_TEST_URL=f"http://127.0.0.1:{18839+index}/",
             GEOMETRY_FEEDBACK_DIR="/tmp/geometry-integration-feedback-"+label)
    Path(env["GEOMETRY_FEEDBACK_DIR"]).mkdir(exist_ok=True)
    with (path/"server.log").open("wb") as serverlog:
        server=subprocess.Popen([sys.executable,"-Bu","geometry-web/start_local.py","--port",str(18839+index)],stdout=serverlog,stderr=subprocess.STDOUT,env=env)
        try:
            for attempt in range(45):
                assert server.poll() is None
                probe=subprocess.run([sys.executable,"-B","geometry-web/runtime_version.py","--probe",str(18839+index)],env=env,capture_output=True)
                if probe.returncode==0:break
                time.sleep(1)
            assert probe.returncode==0,probe.stderr
            (path/"runtime.json").write_bytes(probe.stdout)
            with (path/"stdout.log").open("wb") as stdout, (path/"stderr.log").open("wb") as stderr:
                cmd=["node","--require",observer,"geometry-web/cdp_test.js"]
                actual=subprocess.run(cmd,env=env,stdout=stdout,stderr=stderr,timeout=470)
        finally:
            server.terminate()
            try:server.wait(timeout=12)
            except subprocess.TimeoutExpired:server.kill();server.wait()
    lines=(path/"stdout.log").read_text().splitlines()
    cdp,=[json.loads(l[11:]) for l in lines if l.startswith("CDP_RESULT ")]
    print(label,actual.returncode,cdp.get("sections"),str(cdp.get("fatal"))[:380],flush=True)
    evidence=json.loads((path/"observations.json").read_text())
    assert cdp["unexpectedBrowserExceptions"]==cdp["failedAssertions"]==0
    expected=0 if label in ("fixed","restore") else 1
    assert actual.returncode==expected
    if expected==0:
        assert cdp["completed"] and cdp.get("fatal") is None and cdp["sections"]=={section:expected_count}
        assert helper.read_bytes()==original
        mobile=[e for e in evidence if e["width"]==390 and e["label"]=="tabs-ready"]
        assert mobile and all(e["tabs"]["width"]>0 for e in mobile)
        events=mobile[0]["events"]
        wheel=[i for i,e in enumerate(events) if e["width"]==390 and e["type"]=="wheel" and e["trusted"]]
        hits=[(i,e) for i,e in enumerate(events) if e["width"]==390 and 'id="workspaceToggleRight"' in e["id"] and e["type"] in ("pointerdown","pointerup","click")]
        assert wheel and [e["type"] for _,e in hits[:3]]==["pointerdown","pointerup","click"] and all(e["trusted"] for _,e in hits[:3]) and wheel[0]<hits[0][0],(wheel,hits)
    else:
        assert cdp["sections"]=={section:desktop_count} and not cdp["completed"]
        marker="SOURCE_FACE_INSPECTOR_CENTER_HIT" if label=="withdraw-wheel" else "querySelector('#faceInspectorTabs').getBoundingClientRect().width>0"
        assert marker in cdp["fatal"],cdp["fatal"]
    (path/"result.json").write_text(json.dumps({"source":head,"stage":label,"section":section,"helper_sha256":original_hash,"exit":actual.returncode,
        "sections":cdp["sections"],"fatal":cdp.get("fatal"),"exceptions":cdp["unexpectedBrowserExceptions"]},indent=2))

for index,label in enumerate(cases):
    if label=="withdraw-wheel":
        assert original.count(b"if (initial.deltaX) {")==1
        helper.write_bytes(original.replace(b"if (initial.deltaX) {",b"if (false && initial.deltaX) {"))
        (output/"withdrawal.patch").write_bytes(subprocess.check_output(["git","diff","--",str(helper)]))
    try:run_case(label,index)
    finally:
        if label=="withdraw-wheel":helper.write_bytes(original)
assert not subprocess.check_output(["git","diff","--name-only","HEAD"])
print(section,cases,"verified by the original real browser harness.")
