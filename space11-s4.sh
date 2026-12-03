#!/usr/bin/env bash
set -euo pipefail
dir="$TMPDIR/h4-walk/evidence/stage1-main-20261202/scripts"
libdir="$TMPDIR/h4-walk/evidence/e2e-flow-20261128/scripts"
mkdir -p "$dir" "$libdir"
cp "$WITNESS_LIB" "$libdir/lib.js"
export FLOW_PDF="$TESTED_ROOT/geometry-web/docs/fixtures/issue54-public-rooms.pdf" VW="$WIDTH" PHASE=A
case "$WIDTH" in 1400) export VH=900;;390) export VH=844;; *) exit 2;; esac
walk=evidence/stage1-main-20261202/scripts/walk_flow.js
git -C "$TESTED_ROOT" show "$TESTED_SHA:$walk" > "$OUT/h4-original-walk.js"
export S4_WALK="$dir/walk_flow.js"
python3 - <<'PY'
import hashlib,os
from pathlib import Path
src=Path(os.environ["OUT"],"h4-original-walk.js").read_bytes()
mark=b"  await step('S5_FINISH_AND_FILL',"
assert src.count(mark)==1
before,after=src.split(mark)
assert before.count(b"  await step(")==4 and b"'S4_SPACE_COPY_HAS_INDEPENDENT_WORLD_ID'" in before
out=before+b"  R.errors=S.errs; await S.b.close(); return;\n"+mark+after
Path(os.environ["S4_WALK"]).write_bytes(out)
print("H4 S1-S4 unchanged bytes",len(before),hashlib.sha256(before).hexdigest())
PY
cp "$S4_WALK" "$OUT/h4-s1-s4.js"
rc=0
node "$S4_WALK" > "$OUT/s4.log" 2>&1 || rc=$?
tail -14 "$OUT/s4.log"
export WALK_EXIT="$rc"
python3 - <<'PY'
import json,os
from pathlib import Path
r=json.loads(Path(os.environ["OUT"],"walk_flow.A-"+os.environ["WIDTH"]+".result.json").read_bytes())
checks={c["code"]:c["pass"] for c in r["checks"]}
assert r.get("fatal") is None and all(not e.startswith("PAGEERR ") for e in r.get("errors",[])),r.get("fatal") or r.get("errors")
assert [s["name"][:2] for s in r["steps"]]==["S1","S2","S3","S4"] and all(s["status"]=="done" for s in r["steps"][:3]),r["steps"]
assert checks["S4_REAL_3D_CEILING_CONTROL"] and checks["S4_SELECT_CEILING_ZERO_WRITE"],checks
if os.environ["MODE"]=="before":
    assert os.environ["WALK_EXIT"]=="1" and not r["pass"]
    assert {k for k,v in checks.items() if not v}=={"S4_SPACE_CEILING_IS_ENTERABLE_FACE","S4_PLACE_AND_BUILD_SPACE_REACHED"},checks
    assert "S4_SPACE_CEILING_IS_ENTERABLE_FACE" in r["steps"][-1]["error"]
else:
    assert os.environ["WALK_EXIT"]=="0" and r["pass"] and checks["S4_SPACE_COPY_HAS_INDEPENDENT_WORLD_ID"] and checks["S4_SPACE_CEILING_IS_ENTERABLE_FACE"],checks
print("verified",os.environ["MODE"],os.environ["WIDTH"],checks)
PY
