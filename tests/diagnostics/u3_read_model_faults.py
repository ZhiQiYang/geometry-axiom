"""U3 (#527 P527-3) read-model fault injection; author-side, not a Mutation receipt.

Each fault forces one derivation wrapper in geometry-web/web_bridge.c to fail.
Three phases per fault, all against the single named test
test_U3_read_model_is_complete_or_explicitly_unverifiable:

  fault           wrapper fails, verification present  -> must PASS (host is
                  published as readModel:"unverifiable" with no partial arrays)
  fault+withdrawn wrapper fails, verification removed  -> must FAIL on a named
                  U3_NATIVE_* assertion (the pre-fix truncation / key:null)
  baseline        no fault                              -> must PASS

Each variant is written in place and built by the registry builder into a
private directory; the original bytes are always restored (checked at the end).
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "geometry-web/web_bridge.c"
TEST = "tests.test_u3_face_projection.U3FaceProjection.test_U3_read_model_is_complete_or_explicitly_unverifiable"
FAULTS = {
    "U3_FAULT_MEMBER_FOOTPRINT": (
        "    return timber_a0_footprint_uv(p, t, a, rect);\n",
        "    (void)p; (void)t; (void)a; (void)rect; return false;\n"),
    "U3_FAULT_EDGE_SEGMENT": (
        "    return loop_get_edge_segment(loop, e, segment);\n",
        "    (void)loop; (void)e; (void)segment; return false;\n"),
    "U3_FAULT_EDGE_KEY": (
        "    return dp_edge_key(&g_world, p, c, h, e, key, n);\n",
        "    (void)p; (void)c; (void)h; (void)e; (void)key; (void)n; return false;\n"),
}
WITHDRAW = ("static const char *surface_derived_unverifiable(const PlacementSurface *p, const FinishSurface *finish)\n{\n",
            "static const char *surface_derived_unverifiable(const PlacementSurface *p, const FinishSurface *finish)\n{\n    if (p || !p) return NULL;\n")


def mutate(text, pairs):
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit("U3_FAULT_ANCHOR_MISSING: " + old.strip()[:80])
        text = text.replace(old, new)
    return text


def build(text, out_dir, log_dir):
    """Write the variant in place and build it through the registry builder (same
    flags and freshness sidecar as tests/diagnostics/u3_native_projection_withdrawals.py);
    the caller restores the original bytes in a finally block."""
    sys.path.insert(0, str(ROOT / "tests" / "diagnostics"))
    import u3_native_projection_withdrawals as registry_build
    SOURCE.write_text(text, encoding="utf-8")
    log_dir.mkdir(parents=True, exist_ok=True)
    return Path(registry_build.build(out_dir, log_dir))


def run(binary):
    result = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", TEST], cwd=ROOT,
                            env=dict(os.environ, GEOMETRY_TEST_BRIDGE=str(binary)),
                            capture_output=True, text=True, timeout=300)
    names = sorted(set(re.findall(r"U3_NATIVE_[A-Z_]+", result.stderr)))
    errors = "ERROR:" in result.stderr or "Traceback" in result.stderr and "AssertionError" not in result.stderr
    return result.returncode, names, errors, result.stderr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    original = SOURCE.read_text(encoding="utf-8")
    rows, ok = [], True
    for name, pair in FAULTS.items():
        mutate(original, [pair, WITHDRAW])
        phases = []
        for label, pairs, want in (("fault", [pair], 0), ("fault+withdrawn", [pair, WITHDRAW], 1), ("baseline", [], 0)):
            tag = "%s-%s" % (name, label.replace("+", "-"))
            try:
                binary = build(mutate(original, pairs), args.out / "bin" / tag, args.out / "build" / tag)
                code, names, errors, stderr = run(binary)
            finally:
                SOURCE.write_text(original, encoding="utf-8")
            (args.out / (tag + ".stderr")).write_text(stderr, encoding="utf-8")
            good = (code == 0) if want == 0 else (code != 0 and bool(names) and not errors)
            ok &= good
            phases.append({"phase": label, "exit": code, "named": names, "errors": errors, "expected": want, "ok": good})
        rows.append({"fault": name, "phases": phases})
        print("%s: %s %s" % (name, "/".join(str(p["exit"] and 1) for p in phases),
                             phases[1]["named"]))
    if SOURCE.read_text(encoding="utf-8") != original:
        raise SystemExit("U3_FAULT_SOURCE_CHANGED")
    (args.out / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("U3_READ_MODEL_FAULTS", "ok" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
