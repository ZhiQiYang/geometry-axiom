"""供 H3 Node viewer 測試取得真原生小場景與 500 支場景；不輸出收據。"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from test_h3_space_skeleton import H3SpaceSkeleton, request, sm


def main():
    small_test, large_test = H3SpaceSkeleton(), H3SpaceSkeleton()
    small_test.setUpClass()
    large_test.setUpClass()
    try:
        small = small_test.fixture(-1)
        large = large_test.large_fixture()
        result = {}
        for name, case in (("small", small), ("large", large)):
            refs = case.command("references")
            data = request(case.command("dump")["text"], ids=[r["id"] for r in refs["timbers"]])
            result[name] = {"references": refs, "model": sm.preview(data, base_executable=large_test.base)}
        print(json.dumps(result, ensure_ascii=False))
    finally:
        small_test.doCleanups()
        large_test.doCleanups()


if __name__ == "__main__":
    main()
