"""Observe W7's existing limits on the H2 tail; this is not an S2 implementation.

Uses a real, separately fingerprinted bridge and the existing public native
request protocol. Each probe preserves the complete reply and before/after
state fingerprints. No browser or complete-wrap claim follows from this file.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from test_r03_beam_native import BeamNative
from r03_composition.beam_cases import beam_case


def fingerprint(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


def run(output):
    BeamNative.setUpClass()
    rows = []
    cases = [
        ("explicit-low-whole-room", [], True, None),
        ("vertical-side", ["line surface 1 origin 0 1600 2400 u +x v +z outline 0,0 3740,0 3740,300 0,300"], False, "UNSUPPORTED_SCOPE"),
        ("wall-beam", ["line beam 20 along x from 0 to 3740 at 50 width 100 depth 300 top 2700"], False, "BEAM_SCOPE"),
        ("explicit-bottom-footprint", ["line surface 1 origin 0 0 2361 u +x v +y outline 0,1600 3740,1600 3740,1700 0,1700"], False, "BEAM_SCOPE"),
        ("narrow-26-low-whole-room", ["line beam 20 along x from 0 to 3740 at 1650 width 26 depth 300 top 2700"], True, None),
    ]
    for name, commands, accepted, expected_code in cases:
        harness = BeamNative("test_N09_explicit_low_finish_uses_its_real_height")
        try:
            harness.setUp()
            case = beam_case()
            case["ceiling_z"] = 2361
            harness.setup_case(case)
            for command in commands:
                harness.ok(command)
            before = harness.snapshot()
            request = harness.request()
            reply = harness.packet("framing-template-preview", request)
            assert bool(reply.get("ok")) == accepted, "S2_EXISTING_SCOPE: " + name + repr(reply)
            if accepted:
                assert reply["preview"]["valid"], "S2_EXISTING_LOW_VALID"
                assert reply["preview"]["beam"]["mode"] == "clear", "S2_EXISTING_LOW_CLEAR"
                terminal = harness.terminal(reply, cancel=True)
                assert terminal.get("cancelled"), "S2_EXISTING_CANCEL"
            else:
                assert reply.get("code") == expected_code, "S2_EXISTING_REFUSAL: " + name
                assert "preview" not in reply, "S2_EXISTING_NO_PARTIAL"
                terminal = None
            after = harness.snapshot()
            assert before == after, "S2_EXISTING_ZERO_WRITE: " + name
            row = {"case": name, "input": case, "commands": commands,
                   "request": request, "reply": deepcopy(reply), "cancel": terminal,
                   "before_sha256": fingerprint(before), "after_sha256": fingerprint(after),
                   "zero_write": True, "app_verified": False}
            rows.append(row)
            print(json.dumps({"case": name, "ok": reply.get("ok"),
                              "code": reply.get("code"), "error": reply.get("error"),
                              "member_count": len(reply.get("preview", {}).get("members", [])) if accepted else None,
                              "zero_write": True}, ensure_ascii=False))
        finally:
            harness.doCleanups()
    executable = Path(os.environ["GEOMETRY_TEST_BRIDGE"])
    result = {"schema": "r03-beam-wrap-existing-scope/1", "product_change": False,
              "complete_wrap_verified": False, "binary_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
              "rows": rows}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
