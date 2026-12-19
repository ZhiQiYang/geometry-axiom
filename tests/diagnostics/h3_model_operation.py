"""Real model producer/replay port for H3's Node workspace integration tests."""
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / "geometry-web", ROOT / "geometry-core"):
    sys.path.insert(0, str(path))
import space_modeling
import model_update
from modeling import verify_package

data = json.load(sys.stdin)
operation = sys.argv[1]
if operation == "update":
    result = model_update.prepare_update(data)
elif operation == "verify":
    result = verify_package(data)
elif operation == "replay":
    result = space_modeling.replay_stored(data["input"], data["result"])
else:
    raise ValueError("Unknown operation")
print(json.dumps(result, ensure_ascii=False))
