"""Show that P-SHELL-CONNECTED changes clause behavior, without editing source.

Two closed boxes separated by 10 mm cannot form one D21 shell. This diagnostic
is not added to the regression suite and is not counted among the new guards.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "geometry-core"))
from geometry_kernel import BoxDef, EvaluationError, FrameDef, Provenance
from geometry_kernel import geometry as geo

if "--mutant" in sys.argv:
    path = ROOT / "geometry-core/geometry_kernel/geometry.py"
    source = path.read_text()
    old = "if require_connected and len(groups) != 1:"
    assert source.count(old) == 1
    # Exactly the same source mutation as the stored existing-suite receipts.
    exec(compile(source.replace(old, "if False:", 1), str(path), "exec"), geo.__dict__)

def box(origin, identifier):
    frame = FrameDef(origin, (1, 0, 0), (0, 1, 0), (0, 0, 1))
    origins = tuple(Provenance(("box", identifier), ("face", i), (identifier, i)) for i in range(6))
    return geo.box_geometry(BoxDef(frame, (0, 0, 0), (10, 10, 10), origins))

first, second = box((0, 0, 0), 1), box((20, 0, 0), 2)
try:
    result = geo.analyze_shell(first.faces + second.faces)
    print(json.dumps({"accepted_as_one_shell": True, "analysis": result}, default=str, sort_keys=True))
except EvaluationError as error:
    print(json.dumps({"accepted_as_one_shell": False, "status": error.status,
                      "code": error.code, "message": error.message}, sort_keys=True))
