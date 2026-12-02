"""Replay one validated manifest stage. Keep raw stdout/stderr and exact named outcomes."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

manifest = json.loads(Path(sys.argv[1]).read_text())
stage = sys.argv[2]
out = Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
counter = 0


def replay(check):
    global counter
    counter += 1
    target = check["command"]["target"]
    expected = check["expected"]
    node = target.endswith(".js")
    cmd = ["node","--test","--test-reporter=tap", target] if node else ["python3","-B","-m","unittest","-v",target]
    run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    raw = (run.stdout + run.stderr).decode()
    tag = f"{counter:03d}-{Path(target).stem}"
    (out / (tag+".stdout")).write_bytes(run.stdout)
    (out / (tag+".stderr")).write_bytes(run.stderr)
    expected_names = {f["test"] for f in expected.get("failures",[])}
    if node:
        total = re.findall(r"^# tests (\d+)$", raw, re.M)
        failures = re.findall(r"^not ok \d+ - (.+?)\s*$", raw, re.M)
        assert re.search(r"^# skipped 0$", raw, re.M) and re.search(r"^# cancelled 0$", raw, re.M), raw
    else:
        total = re.findall(r"^Ran (\d+) tests? in ", raw, re.M)
        failures = [f"test_b183_surface_frame.SurfaceFrame.{name}" for name in re.findall(r"^FAIL: (\w+)",raw,re.M)]
        assert "ERROR:" not in raw and "skipped=" not in raw,raw
    assert len(total)==1 and int(total[0])==expected["total"], raw
    assert set(failures)==expected_names and len(failures)==len(expected_names), raw
    assert run.returncode==int(bool(expected_names)), raw
    for f in expected.get("failures",[]):
        assert f["marker"] in raw, raw
    print(tag, run.returncode, total, failures, flush=True)


def bridge():
    subprocess.run(["python3","-B","tests/binaries.py","build","bridge"],check=True)


bridge()
os.environ["GEOMETRY_TEST_BRIDGE"] = "/tmp/geometry-tests/bridge"
for check in next(s for s in manifest["steps"] if s["artifact_id"]==stage)["checks"]:
    replay(check)
if stage=="P":
    for withdrawal in manifest["withdrawals"]:
        path=Path(withdrawal["path"])
        data=path.read_bytes()
        assert hashlib.sha256(data).hexdigest()==withdrawal["source_sha256"]
        before=withdrawal["before"].encode()
        assert data.count(before)==1
        print("withdraw",withdrawal["id"],flush=True)
        try:
            path.write_bytes(data.replace(before,withdrawal["after"].encode()))
            if path.suffix==".c":
                bridge()
            for check in withdrawal["checks"]:
                replay(check)
        finally:
            path.write_bytes(data)
        if path.suffix==".c":
            bridge()
        for check in withdrawal["checks"]:
            replay({**check,"expected":{"outcome":"pass","total":check["expected"]["total"]}})
