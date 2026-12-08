"""Replay five named withdrawals of the independent S2 geometry oracle.

Each withdrawal runs the unchanged T tests in an isolated directory, records
baseline / withdrawn / restored output, and requires 0 / 1 / 0 with a named
AssertionError. This diagnostic does not edit product code, touch the formal
mutation ledger, or claim native/App coverage.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tests" / "r03_beam_wrap"
TEST = "test_r03_beam_wrap_geometry_oracle.py"
MUTATIONS = [
    {
        "name": "S2_ODD_WIDTH_POSITIVE",
        "old": 'upper = _range(center + width - width // 2, "beam positive side")',
        "new": 'upper = _range(center + width // 2, "beam positive side")',
        "assertion": "S2_HAND_GEOMETRY_EVERY_VALUE",
        "meaning": "withdraw the odd-width positive-side millimetre",
    },
    {
        "name": "S2_OPEN_INTERVAL_CONTACT",
        "old": "return max(a[0], b[0]) < min(a[1], b[1])",
        "new": "return max(a[0], b[0]) <= min(a[1], b[1])",
        "assertion": "S2_HAND_GEOMETRY_EVERY_VALUE",
        "meaning": "treat mere normal-layer contact as positive overlap",
    },
    {
        "name": "S2_STRUCTURE_NORMAL",
        "old": "n = [side * x for x in normal]",
        "new": "n = [x for x in normal]",
        "assertion": "S2_HAND_GEOMETRY_EVERY_VALUE",
        "meaning": "ignore the selected structure side on a vertical face",
    },
    {
        "name": "S2_SELECTED_FACE_WIDTH",
        "old": '"can_fit_full_width": width >= timber_width,',
        "new": '"can_fit_full_width": beam["width"] >= timber_width,',
        "assertion": "S2_WIDER_SELECTED_FACE_ONLY_NECESSARY",
        "meaning": "substitute RC beam width for the explicitly selected face width",
    },
    {
        "name": "S2_UNKNOWN_NOT_ZERO",
        "old": '"members": None, "support_relations": None,',
        "new": '"members": [], "support_relations": [],',
        "assertion": "S2_UNKNOWN_MEMBERS_NOT_ZERO",
        "meaning": "misrepresent unknown members/supports as an empty complete answer",
    },
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def invoke(directory, log):
    result = subprocess.run([sys.executable, "-B", TEST, "-v"], cwd=directory,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=60)
    log.write_text(result.stdout, encoding="utf-8")
    assert "Ran 7 tests" in result.stdout, "S2_WITHDRAWAL_RAN_ORIGINAL_SUITE"
    assert "ERROR:" not in result.stdout, "S2_WITHDRAWAL_MUST_NOT_ERROR"
    for forbidden in ("SyntaxError", "ImportError", "ModuleNotFoundError"):
        assert forbidden not in result.stdout, "S2_WITHDRAWAL_MUST_REACH_ASSERTION"
    return result


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    originals = {name: (SOURCE / name).read_bytes()
                 for name in ("oracle.py", "cases.json", TEST)}
    code = originals["oracle.py"].decode("utf-8")
    rows = []
    for mutation in MUTATIONS:
        assert code.count(mutation["old"]) == 1, "S2_WITHDRAWAL_UNIQUE_ANCHOR"
        assert mutation["name"] in code, "S2_WITHDRAWAL_NAMED_SOURCE"
        with tempfile.TemporaryDirectory(prefix="r03-s2-withdrawal-") as temporary:
            directory = Path(temporary)
            for name, raw in originals.items():
                (directory / name).write_bytes(raw)
            paths = {stage: output / (mutation["name"] + "." + stage + ".log")
                     for stage in ("baseline", "withdrawn", "restored")}
            baseline = invoke(directory, paths["baseline"])
            assert baseline.returncode == 0, "S2_WITHDRAWAL_BASELINE_GREEN"
            withdrawn = code.replace(mutation["old"], mutation["new"])
            (directory / "oracle.py").write_text(withdrawn, encoding="utf-8")
            failed = invoke(directory, paths["withdrawn"])
            assert failed.returncode == 1, "S2_WITHDRAWAL_EXPECTED_EXIT_ONE"
            assert "AssertionError" in failed.stdout, "S2_WITHDRAWAL_REAL_ASSERTION"
            assert mutation["assertion"] in failed.stdout, "S2_WITHDRAWAL_NAMED_ASSERTION"
            (directory / "oracle.py").write_bytes(originals["oracle.py"])
            restored = invoke(directory, paths["restored"])
            assert restored.returncode == 0, "S2_WITHDRAWAL_RESTORED_GREEN"
            for name, raw in originals.items():
                assert (directory / name).read_bytes() == raw, "S2_WITHDRAWAL_INPUTS_UNCHANGED"
            row = dict(mutation, exits=[baseline.returncode, failed.returncode, restored.returncode],
                       logs={stage: {"file": path.name, "sha256": sha(path.read_bytes())}
                             for stage, path in paths.items()})
            rows.append(row)
            print(json.dumps({"name": row["name"], "exits": row["exits"],
                              "assertion": row["assertion"]}, ensure_ascii=False))
    for name, raw in originals.items():
        assert (SOURCE / name).read_bytes() == raw, "S2_WORKTREE_UNCHANGED"
    receipt = {
        "schema": "r03-beam-wrap-geometry-withdrawals/1",
        "scope": "independent-geometry-oracle-only",
        "formal_mutation_ledger_modified": False,
        "native_or_app_coverage": False,
        "head_at_run": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "python": platform.python_version(),
        "command": [sys.executable, "-B", TEST, "-v"],
        "source_sha256": {name: sha(raw) for name, raw in originals.items()},
        "rows": rows,
    }
    (output / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
