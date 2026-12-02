#!/usr/bin/env python3
"""L6：由原架構工具重建 cdp_test.js 的兩份既有來源宣告。

只保留既有分類、理由與歷史 before；不產生執行收據、不更新成本。
預設逐 bytes 檢查；--write 才寫入兩個原 leaf 檔。
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import architecture_contract as architecture

SOURCE = "geometry-web/cdp_test.js"
REVIEW = "tests/registry-source-reviews/" + SOURCE + ".json"
MANIFEST = "geometry-core/domain-decoupling/product-architecture.json"
FRAGMENT = "product-architecture.d/exclusions/" + SOURCE + ".json"
LEAF = "geometry-core/domain-decoupling/" + FRAGMENT


def generated():
    manifest = architecture.load_manifest(ROOT / MANIFEST)
    previous = json.loads((ROOT / REVIEW).read_bytes())
    assert previous["path"] == SOURCE and previous["schema"] == architecture.SOURCE_REVIEW_SCHEMA
    assert previous["before"] is not None
    current = next(row for row in manifest["exclusions"] if row["path"] == SOURCE)
    assert current == previous["after"], "L6_SOURCE_REVIEW_CURRENT_ENTRY"
    assert SOURCE not in {row["path"] for row in manifest["sources"]}
    historical = deepcopy(manifest)
    position = next(i for i, row in enumerate(historical["exclusions"]) if row["path"] == SOURCE)
    historical["exclusions"][position] = deepcopy(previous["before"])
    reviews = architecture.source_review_files(historical, ROOT, [SOURCE])
    reviewed = json.loads(reviews[REVIEW])
    assert reviewed["before"] == previous["before"]
    assert reviewed["after"]["reason"] == current["reason"]
    after = deepcopy(manifest)
    after["exclusions"][position] = reviewed["after"]
    fragments = architecture.fragment_manifest_files(after)
    return {REVIEW: reviews[REVIEW], LEAF: fragments[FRAGMENT]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for relative, raw in generated().items():
        target = ROOT / relative
        if args.write:
            target.write_bytes(raw)
        assert target.read_bytes() == raw, "L6_SOURCE_REVIEW_EXACT: " + relative
        print("L6_SOURCE_REVIEW_EXACT: " + relative)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

