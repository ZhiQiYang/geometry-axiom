"""Generate a real native s=-1 saved model; no stored mesh or receipt fixture."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests.test_h3_space_skeleton import H3SpaceSkeleton

case = H3SpaceSkeleton()
case.setUpClass()
try:
    fixture = case.fixture(-1)
    scene = fixture.command("dump")["text"]
    record = case.record(scene, [1, 2, 3])
    timber_line = next(line for line in scene.splitlines() if line.startswith("timber 1 "))
    equivalent_scenes = {
        "leading-zero-timber-id": scene.replace(timber_line, timber_line.replace("timber 1 ", "timber 01 ", 1), 1),
        "repeated-timber-definition": scene.replace(timber_line, timber_line + "\n" + timber_line, 1),
    }
    equivalent_records = []
    for name, equivalent_scene in equivalent_scenes.items():
        equivalent_record = case.record(equivalent_scene, [1, 2, 3])
        assert equivalent_record["result"] == record["result"], "H3_SNAPSHOT_NATIVE_EQUIVALENCE: " + name
        equivalent_records.append({"name": name, "record": equivalent_record})
    path = fixture.directory / "h3-model-snapshot.scene"
    path.write_bytes(record["result"]["timbers"]["definitions"]["base_scene"].encode("utf-8"))
    package_snapshot = fixture.command("source-inspect-file " + str(path))
    path.write_bytes(scene.encode("utf-8"))
    snapshot = fixture.command("source-inspect-file " + str(path))
    assert snapshot["ok"] and package_snapshot["ok"], "H3_SNAPSHOT_NATIVE_SOURCE_GRAPH"
    print(json.dumps({"scene": scene, "record": record, "old_record": case.record(), "references": fixture.command("references"),
                      "snapshot": snapshot, "packageSnapshot": package_snapshot,
                      "equivalentRecords": equivalent_records,
                      "live": fixture.command("source-inspect")}, ensure_ascii=False))
finally:
    case.doCleanups()
