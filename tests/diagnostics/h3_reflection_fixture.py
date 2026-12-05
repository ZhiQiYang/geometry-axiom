"""以正式 bridge 操作建立 H3 的 s=-1 夾具，輸出真 dump 與原生讀值。

用法：python -B tests/diagnostics/h3_reflection_fixture.py --out /tmp/h3-reflection-scene
輸出不是量測收據；不寫入任何 repo 產品或證據檔。
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from test_h3_reflection import H3Reflection, FRAMES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    target = options.out.resolve()
    if target == ROOT or ROOT in target.parents:
        parser.error("--out 須在 checkout 之外")
    target.mkdir(parents=True, exist_ok=False)
    test = H3Reflection()
    test.setUpClass()
    try:
        case = test.fixture(-1, FRAMES[0])
        (target / "reflection.scene").write_bytes(case.command("dump")["text"].encode("utf-8"))
        for name, value in test.data(case.command).items():
            (target / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    finally:
        test.doCleanups()


if __name__ == "__main__":
    main()
