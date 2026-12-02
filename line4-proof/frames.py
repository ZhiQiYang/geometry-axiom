"""Observe six screenshots in the original walk and use its original six-phase verdict."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
stage=sys.argv[1]
assert stage in ("T","V")
source=Path("tests/diagnostics/b183/scripts/walk_flow.js")
original=source.read_bytes()
assert hashlib.sha256(original).hexdigest()==("04e08cbd4933b2ad3d2d93c7a79660525ec7d3d9b47f488ba7dd4ade716cf8aa" if stage=='T' else "b9d65ef81bb40f8ff60ddf740761dce53cc5b66f029b6ea479359c6086317e2a")
anchors={
    "  const probe = await Pointer.clickWithProof(S,": "  if(requiredMarker) await shot('E12-card-entry');\n",
    "    rec.param.previewPointer = await Pointer.clickWithProof(": "    await shot('E10-lesson-and-preview');\n",
    "    ok('S5_THRESHOLD_RETURN_KEEPS_DRAFT',": "    await shot('E8-returned-threshold');\n",
    "    rec.fileMenuPointer = await Pointer.clickWithProof(": "    await shot('E11-file-menu');\n",
}
code=original
for anchor,shot in anchors.items():
    assert code.count(anchor.encode())==1
    code=code.replace(anchor.encode(),shot.encode()+anchor.encode())
tmp=Path(os.environ["TMPDIR"])/"results"
try:
    source.write_bytes(code)
    assert subprocess.check_output(["git","diff","--name-only","HEAD"]).decode().strip()==str(source)
    ret=subprocess.run(["bash",str(source.parent/"run_flow.sh"),str(Path.cwd()),"18883",str(tmp),"1400","390"]).returncode
    assert ret==int(stage=="T")
    args=["python3","-B",str(source.parent/"verify_checks.py"),str(tmp)]
    if stage=="T":
        for w in (1400,390):
            for check in ["S5_FINISH_FRAME_FROM_FACE_PLACEMENT","S5_MATERIAL_RETURNS_TO_FINISH_FORM","S5_THRESHOLD_RETURN_KEEPS_DRAFT"]:
                args+=["--expect-false",f"{w}:{check}"]
        for check in ["S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON","SAVE_A_FILE_MENU_CLICKABLE_IN_FACE","B0_CARD_ENTER_BUTTON_CLICKABLE"]:
            args+=["--expect-false",f"390:{check}"]
    subprocess.run(args,check=True)
finally:
    source.write_bytes(original)
assert not subprocess.check_output(["git","diff","--name-only","HEAD"])
out=Path(os.environ["RUNNER_TEMP"])/"frames";out.mkdir()
for w in (1400,390):
    for phase,name in [("A","5-finish-form-prefill"),("A","5-after-material-return"),("A","E8-returned-threshold"),("A","E10-lesson-and-preview"),("A","E11-file-menu"),("B","E12-card-entry")]:
        src=tmp/"screens"/f"{phase}-{w}-{name}.png";assert src.read_bytes().startswith(b"\x89PNG")
        shutil.copyfile(src,out/src.name)
    for phase in "ABC":
        src=tmp/f"walk_flow.{phase}-{w}.result.json";shutil.copyfile(src,out/src.name)

