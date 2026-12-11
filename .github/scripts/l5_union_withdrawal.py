"""Run named L5 union guard withdrawals in private copies, saving raw output."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent

WITHDRAWALS = [
    (
        "both-sides", "test_union_expression_keeps_every_item_and_provenance", "L5_UNION_BOTH_SIDES",
        "        for side in (a, b):\n",
        "        for side in (a,):\n", 2,
    ),
    (
        "no-drop", "test_removal_from_either_side_blocks", "L5_UNION_NO_DROP",
        '    require(set(base) <= set(side), "L5_UNION_REMOVAL",\n'
        '            binding + ": " + label + " removed a base item")\n'
        '    require([item for item in side if item in base] == list(base),\n'
        '            "L5_UNION_REORDER", binding + ": " + label + " reordered base items")\n',
        "    pass\n", 1,
    ),
    (
        "history-pin", "test_changed_historical_value_blocks", "L5_UNION_PIN_UNCHANGED",
        '        for key, value in original.items():\n'
        '            require(a[key] == value and type(a[key]) is type(value)\n'
        '                    and b[key] == value and type(b[key]) is type(value),\n'
        '                    "L5_UNION_VALUE", binding + ": base value changed: " + key)\n',
        "", 1,
    ),
    (
        "same-key", "test_same_new_key_with_different_values_blocks", "L5_UNION_COLLISION",
        '        for key in set(a) & set(b):\n'
        '            require(a[key] == b[key] and type(a[key]) is type(b[key]),\n'
        '                    "L5_UNION_VALUE", binding + ": same key has different values: " + key)\n',
        "", 1,
    ),
    (
        "outside-bytes", "test_changed_assertion_blocks_even_with_valid_additions",
        "L5_UNION_ASSERTION_UNCHANGED",
        '        require(parsed[0][1] == parsed[1][1] == parsed[2][1],\n',
        '        require(True,\n', 1,
    ),
    (
        "comments", "test_comments_are_not_dropped", "L5_UNION_NO_COMMENT_DROP",
        '        require(not any(token.type == tokenize.COMMENT for token in tokens),\n',
        '        require(True,\n', 1,
    ),
    (
        "duplicates", "test_duplicate_mapping_keys_block", "L5_UNION_NO_DUPLICATE",
        '    require(len(items) == len(set(items)), "L5_UNION_DUPLICATE",\n',
        '    require(True, "L5_UNION_DUPLICATE",\n', 1,
    ),
    (
        "manual-only", "test_union_expression_keeps_every_item_and_provenance",
        "L5_UNION_MANUAL_ONLY",
        '    report = {"schema": SCHEMA, "auto_apply": False, "manual_review_required": True,\n',
        '    report = {"schema": SCHEMA, "auto_apply": True, "manual_review_required": True,\n', 1,
    ),
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def execute(root, output, label, test):
    command = [sys.executable, "-B", str(root / "test_l5_union_suggestion.py"),
               "UnionSuggestion." + test]
    process = subprocess.run(command, cwd=root, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=30)
    stdout = output / ("union-" + label + ".stdout.log")
    stderr = output / ("union-" + label + ".stderr.log")
    stdout.write_bytes(process.stdout)
    stderr.write_bytes(process.stderr)
    return {"command": command, "cwd": str(root), "exit": process.returncode,
            "stdout": stdout.name, "stdout_sha256": sha(process.stdout),
            "stderr": stderr.name, "stderr_sha256": sha(process.stderr)}, process.stderr


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    product = (HERE / "l5_union_suggestion.py").read_bytes()
    test_bytes = (HERE / "test_l5_union_suggestion.py").read_bytes()
    original = product.decode("utf-8")
    require(b"\r" not in product and b"\r" not in test_bytes, "sources must use pure LF")
    report = {"schema": "geometry-l5-union-withdrawal/1", "product_sha256": sha(product),
              "tests_sha256": sha(test_bytes), "withdrawals": []}
    with tempfile.TemporaryDirectory(prefix="l5-union-withdrawal-") as folder:
        root = Path(folder)
        target = root / "l5_union_suggestion.py"
        (root / "test_l5_union_suggestion.py").write_bytes(test_bytes)
        for name, test, marker, old, new, count in WITHDRAWALS:
            require(original.count(old) == count, name + ": product anchor drifted")
            states = []
            try:
                for state, source in (("green", original),
                                      ("red", original.replace(old, new)),
                                      ("restored", original)):
                    target.write_text(source, encoding="utf-8", newline="\n")
                    row, error = execute(root, args.output, name + "-" + state, test)
                    row["state"] = state
                    states.append(row)
                    if state == "red":
                        require(row["exit"] == 1, name + ": withdrawal did not exit 1")
                        require(b"ERROR:" not in error and b"errors=" not in error
                                and b"skipped=" not in error,
                                name + ": error/skip does not count as assertion red")
                        assertions = re.findall(
                            rb"^AssertionError:[\s\S]*?(?=^[-=]{20,}|\Z)", error, re.M)
                        require(any(marker.encode() in assertion for assertion in assertions),
                                name + ": wrong named assertion")
                        require(("FAIL: " + test + " ").encode() in error,
                                name + ": wrong test failed")
                    else:
                        require(row["exit"] == 0 and error.rstrip().endswith(b"OK"),
                                name + ": green/restored run failed")
            finally:
                target.write_bytes(product)
            report["withdrawals"].append({"name": name, "test": test, "marker": marker,
                                           "states": states})
    require((HERE / "l5_union_suggestion.py").read_bytes() == product
            and (HERE / "test_l5_union_suggestion.py").read_bytes() == test_bytes,
            "real source files changed")
    path = args.output / "union-withdrawal-summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "withdrawals": len(report["withdrawals"]),
                      "exits": [[state["exit"] for state in row["states"]]
                                for row in report["withdrawals"]],
                      "summary": str(path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
