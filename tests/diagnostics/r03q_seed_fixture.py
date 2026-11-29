#!/usr/bin/env python3
"""Reproduce Y1's small, real v2 seed without changing the three Q witnesses.

The frozen Z2 adapter supplies every expected member. An optional existing
bridge run checks the complete v2 preview, commits it, and counts real guides.
This tool never builds a binary or starts a service/browser.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import types

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = "tests/diagnostics/r03_openings_q_oracle/adapter.py"
DEFAULT_FIXTURE = "tests/fixtures/r03q-y1-seed-golden.json"
POLICIES = dict(seam_retreat="none", r_butt=False, mark_mode="fixed_jig", opening_rule="g_research")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def load_adapter(root):
    path = root / ADAPTER
    data = path.read_bytes()
    module = types.ModuleType("r03q_y1_seed_adapter")
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(data, str(path), "exec"), module.__dict__)
    return module, sha(data)


def source_hashes(root, adapter, adapter_hash):
    result = {ADAPTER: adapter_hash,
              "tests/diagnostics/r03q_seed_fixture.py": sha(Path(__file__).read_bytes())}
    for name, digest in adapter.verify_sources(root).items():
        path = "tests/diagnostics/r03_openings_q_oracle/" + name if "/" not in name else name
        result[path] = digest
    assert sha((root / ADAPTER).read_bytes()) == adapter_hash, "R03Q_SEED_ADAPTER_SOURCE_STABLE"
    return dict(sorted(result.items()))


def generate(root):
    adapter, adapter_hash = load_adapter(root)
    sources = source_hashes(root, adapter, adapter_hash)
    case = deepcopy(adapter.fixtures()["rectangle"])
    case["outer"] = [[0, 0], [3740, 0], [3740, 1000], [0, 1000]]
    result = adapter.expected(case, root)
    assert result["status"] == "geometry_ok", "R03Q_SEED_Z2_ACCEPTANCE: " + repr(result)
    assert result["input"]["policies"] == POLICIES, "R03Q_SEED_EXPLICIT_POLICIES"
    assert not result["independent_failures"], "R03Q_SEED_INDEPENDENT_CHECKER"
    marks = sorted({m["at"] for m in result["policy_a_members"]
                    if m["kind"] == "secondary" and m.get("mark_role") == "mark"})
    assert 0 < len(marks) <= 4, "R03Q_SEED_GUIDE_BUDGET"
    members = [dict(kind=row[0], role=row[1], priority=row[2], axis=row[3],
                    rect=list(row[4:8]), length=row[8])
               for row in adapter.canonical_members(result)]
    artifact = dict(schema="r03q-y1-seed-fixture/1", id="rectangle_seed_v2", kind=None,
                    rect=None, input=case, members=members, marks=marks, guideCount=len(marks),
                    template=dict(id="flat-ceiling", version=2, policyFingerprint=adapter.V2_POLICY),
                    oracle=dict(status=result["status"], policies=POLICIES,
                                independentFailures=result["independent_failures"]), sources=sources)
    assert source_hashes(root, adapter, adapter_hash) == sources, "R03Q_SEED_GENERATION_SOURCE_STABLE"
    return artifact, adapter, adapter_hash


class Bridge:
    def __init__(self, executable, root, out):
        if os.name != "nt":
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            if soft != resource.RLIM_INFINITY and soft < 16 * 1024 * 1024:
                resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, hard))
        self.out = out
        self.stdin_log = (out / "bridge.stdin").open("wb")
        self.stdout_log = (out / "bridge.stdout").open("wb")
        self.stderr_log = (out / "bridge.stderr").open("wb")
        self.process = subprocess.Popen([str(executable)], cwd=root, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.stderr_log)
        self.lines = queue.Queue()
        self.receipts = []
        self.sequence = 0
        self.thread = threading.Thread(target=self.pump, daemon=True)
        self.thread.start()

    def pump(self):
        try:
            for line in self.process.stdout:
                self.stdout_log.write(line)
                self.stdout_log.flush()
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def ask(self, command):
        raw = (command + "\n").encode("utf-8")
        self.stdin_log.write(raw)
        self.stdin_log.flush()
        self.process.stdin.write(raw)
        self.process.stdin.flush()
        try:
            raw_reply = self.lines.get(timeout=30)
        except queue.Empty as error:
            raise RuntimeError("R03Q_SEED_BRIDGE_TIMEOUT: " + command) from error
        if raw_reply is None:
            raise RuntimeError("R03Q_SEED_BRIDGE_STOPPED: " + str(self.process.poll()))
        reply = json.loads(raw_reply)
        self.receipts.append(dict(command=command, reply=reply))
        assert reply.get("ok") is True, "R03Q_SEED_NATIVE_COMMAND: " + repr(self.receipts[-1])
        return reply

    def packet(self, command, value):
        self.sequence += 1
        path = self.out / ("request-%02d.json" % self.sequence)
        path.write_bytes(encode(value))
        reply = self.ask(command + " " + str(path))
        self.receipts[-1]["request"] = deepcopy(value)
        return reply

    def close(self):
        self.process.stdin.close()
        try:
            code = self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            code = self.process.wait(timeout=3)
        self.thread.join(timeout=3)
        self.process.stdout.close()
        self.stdin_log.close()
        self.stdout_log.close()
        self.stderr_log.close()
        (self.out / "bridge-receipts.json").write_bytes(encode(self.receipts))
        (self.out / "bridge-exit.json").write_bytes(encode(dict(exit_code=code)))
        return code


def verify_native(root, executable, out, artifact, adapter, adapter_hash):
    out.mkdir(parents=True, exist_ok=False)
    binary_hash = sha(executable.read_bytes())
    (out / "command.json").write_bytes(encode(dict(command=[sys.executable, *sys.argv], cwd=str(root),
        bridge=str(executable), bridge_sha256=binary_hash, sources=artifact["sources"])))
    sidecar = executable.with_name(executable.name + ".fingerprint.json")
    if sidecar.is_file():
        (out / "bridge.fingerprint.json").write_bytes(sidecar.read_bytes())
    case = artifact["input"]
    p = case["params"]
    session = Bridge(executable, root, out)
    report = None
    try:
        session.ask("reset")
        outline = " ".join(str(x) + "," + str(y) for x, y in case["outer"])
        session.ask("line surface 1 origin 0 0 " + str(case["ceiling_z"]) + " u +x v +y outline " + outline)
        revision = session.ask("engineering-read")["revision"]
        material = dict(id="q-y1-seed-board", version=1)
        threshold = dict(parameterId=90, fieldId=1)
        prepared = session.packet("engineering-preview", dict(schema="engineering-transaction/1",
            expectedRevision=revision, operations=[
                dict(op="publish-material", value=dict(**material, kind="panel", name="Y1 v2 seed 板材",
                     width=p["P"], length=p["L"], thickness=str(p["t"]))),
                dict(op="put-parameter", value=dict(id=90, name="Y1 seed 承接", fields=[
                     dict(id=1, name="X", type="dimension", input=str(p["X"]))]))]))
        assert prepared["preview"]["valid"], "R03Q_SEED_MATERIAL_PREVIEW"
        session.ask("engineering-confirm " + str(prepared["preview"]["token"]))
        read = session.packet("framing-template-read", dict(schema="framing-template-read/2",
            boundaryId=1, template=artifact["template"]))
        request = dict(schema="framing-template-generate/1", expectedRevision=read["revision"],
            contextKey=read["contextKey"], definitionFingerprint=read["definitionFingerprint"],
            boundaryId=1, on=1, template=artifact["template"],
            parameters=dict(panelWidth=p["P"], panelLength=p["L"], gap=p["gap"], timberWidth=p["w"],
                            timberDepth=p["h"], maxSecondarySpacing=p["M"]),
            layout=dict(corner="min-min", lengthAlong="v"),
            material=dict(boundary="rc", timber="literal"), sources=dict(panel=material, threshold=threshold))
        before = session.ask("dump")["text"]
        before_revision = session.ask("engineering-read")["revision"]
        assert session.ask("references")["guides"] == [], "R03Q_SEED_EMPTY_GUIDE_BASELINE"
        pending = session.packet("framing-template-preview", request)
        product = pending["preview"]
        adapter.require_product(case, product, root, request, version=2)
        assert session.ask("dump")["text"] == before, "R03Q_SEED_PREVIEW_ZERO_WRITE"
        assert session.ask("engineering-read")["revision"] == before_revision, "R03Q_SEED_PREVIEW_REVISION"
        committed = session.ask("framing-template-confirm " + str(product["token"]) + " " + pending["ownerKey"])
        assert committed["history_changed"] is True, "R03Q_SEED_COMMITTED"
        references = session.ask("references")
        guides = references["guides"]
        assert len(guides) == artifact["guideCount"] <= 4, "R03Q_SEED_REAL_GUIDE_BUDGET"
        assert sorted(g["off"] for g in guides) == artifact["marks"], "R03Q_SEED_REAL_MARK_GUIDES"
        assert [r["geometry"] for r in references["timbers"]] == [r["geometry"] for r in product["members"]], \
            "R03Q_SEED_COMMITTED_EXACT_GEOMETRY"
        assert references["sourceFingerprint"] == product["definitionFingerprint"], "R03Q_SEED_EXACT_COMMIT"
        session.ask("panel-fill-read")
        (out / "seed.scene").write_text(session.ask("dump")["text"], encoding="utf-8")
        assert source_hashes(root, adapter, adapter_hash) == artifact["sources"], "R03Q_SEED_NATIVE_SOURCE_STABLE"
        assert sha(executable.read_bytes()) == binary_hash, "R03Q_SEED_BINARY_STABLE"
        report = dict(schema="r03q-y1-seed-native-check/1", ok=True, version=2,
                      memberCount=len(product["members"]), actualGuideCount=len(guides), marks=artifact["marks"],
                      bridge_sha256=binary_hash, sources=artifact["sources"],
                      checks=["complete ordered Z2 v2 preview", "exact native geometry", "preview zero writes",
                              "commit exact definition fingerprint", "actual guides at most four"])
    finally:
        code = session.close()
    assert code == 0, "R03Q_SEED_BRIDGE_EXIT: " + str(code)
    report["bridge_exit_code"] = code
    (out / "summary.json").write_bytes(encode(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", type=Path)
    mode.add_argument("--check", type=Path)
    parser.add_argument("--bridge", type=Path)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if bool(args.bridge) != bool(args.evidence):
        parser.error("--bridge and --evidence must be provided together")
    root = args.repo.resolve()
    artifact, adapter, adapter_hash = generate(root)
    data = encode(artifact)
    if args.write:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_bytes(data)
    else:
        assert args.check.read_bytes() == data, "R03Q_SEED_FIXTURE_REPRODUCIBLE"
    report = dict(schema=artifact["schema"], memberCount=len(artifact["members"]), guideCount=artifact["guideCount"],
                  marks=artifact["marks"], fixture_sha256=sha(data), policies=POLICIES)
    if args.bridge:
        report["native"] = verify_native(root, args.bridge.resolve(), args.evidence.resolve(), artifact, adapter, adapter_hash)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
