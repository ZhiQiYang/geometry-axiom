#!/usr/bin/env python3
"""X1 executable seam audit, intentionally red until the real flow is connected.

No mock geometry, generated native response, or silent model-to-live adapter.
`audit` stops the asserted end-to-end chain at R13, then independently measures
the existing D07 preview. `existing-chain` measures the separately identified
R02 -> R03 -> schedule/cutting seam after explicit fixture setup. `all` runs both
and is still red if the full chain has a gap. This diagnostic is not a green CI
suite and must not be registered as an end-to-end acceptance test.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "geometry-web"), str(ROOT / "geometry-core")]
import binaries  # noqa: E402

BASE = "f9c911cb17028e1fac633f15a0823f839de00ede"
POLICY = "21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83"
PARAMETERS = {"panelWidth": 915, "panelLength": 1830, "gap": 2,
              "timberWidth": 27, "timberDepth": 33, "maxSecondarySpacing": 367}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def require(value, name, detail=None):
    if not value:
        raise AssertionError(name + ": " + json.dumps(detail, ensure_ascii=False))


def child_stack():
    if os.name != "nt":
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        wanted = 16 * 1024 * 1024
        if soft != resource.RLIM_INFINITY and soft < wanted:
            resource.setrlimit(resource.RLIMIT_STACK,
                               (wanted if hard == resource.RLIM_INFINITY else min(wanted, hard), hard))


class Session:
    """Bounded one-request/one-response native process with raw evidence."""
    def __init__(self, executable, directory):
        self.directory = directory
        self.receipts = []
        self.stderr = (directory / "bridge.stderr.txt").open("wb")
        self.stdout = (directory / "bridge.stdout.jsonl").open("w", encoding="utf-8")
        self.process = subprocess.Popen([str(executable)], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.stderr,
                                        text=True, encoding="utf-8", cwd=ROOT,
                                        preexec_fn=child_stack if os.name != "nt" else None)
        self.queue = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.process.stdout:
            self.queue.put(line)
        self.queue.put(None)

    def command(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()
        try:
            line = self.queue.get(timeout=20)
        except queue.Empty:
            raise RuntimeError("X1_ENVIRONMENT_NATIVE_TIMEOUT: " + command) from None
        if line is None:
            raise RuntimeError("X1_ENVIRONMENT_NATIVE_EXIT: " + repr(self.process.poll()))
        self.stdout.write(line)
        self.stdout.flush()
        reply = json.loads(line)
        self.receipts.append({"command": command, "reply": reply})
        return reply

    def ok(self, command):
        result = self.command(command)
        require(result.get("ok"), "X1_NATIVE_COMMAND", {"command": command, "reply": result})
        return result

    def packet(self, command, value):
        path = self.directory / ("request-%03d.json" % len(self.receipts))
        write_json(path, value)
        result = self.command(command + " " + str(path))
        self.receipts[-1]["request"] = value
        return result

    def apply(self, family, operations):
        read = self.ok(family + "-read")
        pending = self.packet(family + "-preview", {
            "schema": family + "-transaction/1", "expectedRevision": read["revision"],
            "operations": operations})
        require(pending.get("ok") and pending.get("preview", {}).get("valid"),
                "X1_NATIVE_TRANSACTION", pending)
        return self.ok(family + "-confirm " + str(pending["preview"]["token"]))

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
        self.stderr.close()
        self.stdout.close()
        write_json(self.directory / "bridge.receipts.json", self.receipts)


def node(mode, out, **options):
    argv = ["node", str(ROOT / "tests/diagnostics/x1_workflow_values.mjs"),
            "--mode", mode, "--out", str(out)]
    for key, value in options.items():
        argv.extend(["--" + key, str(value)])
    result = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", timeout=45)
    out.with_suffix(".stdout.txt").write_text(result.stdout, encoding="utf-8")
    out.with_suffix(".stderr.txt").write_text(result.stderr, encoding="utf-8")
    require(result.returncode == 0, "X1_NODE_PRODUCT_EVALUATOR", {
        "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
    return json.loads(out.read_text(encoding="utf-8"))


def declaration(session, points, z):
    identifier = session.ok("newid 1")["surfaces"][0]
    ring = " ".join("%d,%d" % tuple(point) for point in points)
    session.ok("line boundary %d outline %s kind room_plan" % (identifier, ring))
    session.ok("line placement %d on boundary %d origin 0 0 %d u +x v +y" %
               (identifier, identifier, z))
    return identifier


def audit(source, args, out):
    stages = []
    def result(name, passed, detail):
        stages.append({"assertion": name, "status": "passed" if passed else "gap", "detail": detail})
        print(("PASS " if passed else "FAIL ") + name, flush=True)
    session = Session(args.bridge, out)
    try:
        session.ok("reset")
        bid = declaration(session, source["reviewedRoom"]["points"], 0)
        scene = session.ok("dump")["text"]
        (out / "reviewed-room.scene").write_text(scene, encoding="utf-8")
        result("X1_PDF_CALIBRATED_INTEGER_ROOM_TO_NATIVE", True,
               {"boundaryId": bid, "placementId": bid, "zMm": 0,
                "nativeSubmission": "reviewed ring submitted through actual boundary/placement commands",
                "browserRoomCollectionNotExercised": True})
        capable = "reconstruction-data/1" in source["hostReaderCapabilities"]
        if capable:
            raise RuntimeError("X1_DIAGNOSTIC_R13_ADAPTER_REQUIRED: R13 is now advertised; "
                               "consume its real record handoff before claiming this seam passes.")
        result("X1_R13_HEIGHT_RC_RECORD_REACHES_D07", capable,
               {"requires": "reconstruction-data/1", "actualReaderCapabilities": source["hostReaderCapabilities"],
                "owner": "R13 / PR #468", "readerHasCapability": capable,
                "blocked": "No height/RC record handoff is installed on this baseline.",
                "noSyntheticRecordPassed": True})
        # This is an explicitly independent D07 probe, not a replacement R13 adapter.
        explicit = {"bottom": 0, "height": 2800, "edges": [0, 1, 2, 3],
                    "floor": "boundary", "ceiling": "boundary", "holes": "none", "wall_thickness": None}
        request = {"base_scene": scene, "mode": "plan", "placement_id": bid,
                   "settings": explicit, "obstacles": []}
        write_json(out / "d07.request.json", request)
        sm = importlib.import_module("space_modeling")
        preview = sm.preview(request, base_executable=str(args.model_base))
        write_json(out / "d07.preview.json", preview)
        require(preview.get("ok"), "X1_D07_REAL_PREVIEW", preview)
        expected_volume = 1960 * 1160 * 2800
        require(int(preview["summary"]["volume_mm3"]) == expected_volume,
                "X1_D07_ACTUAL_CLOSED_VOLUME", preview["summary"])
        result("X1_D07_EXPLICIT_LOCAL_PREVIEW", True,
               {"isContinuationFromR13": False, "reason": "height/RC record unavailable",
                "explicitTestInputs": explicit, "rcState": "unknown; empty obstacles is local test setup",
                "summary": preview["summary"], "expectedVolumeMm3": expected_volume})
        after = session.ok("dump")["text"]
        require(after == scene, "X1_D07_PREVIEW_ISOLATION", {"before": sha(scene.encode()), "after": sha(after.encode())})
        ceiling = next(face for face in preview["summary"]["generated_faces"] if face["label"] == "頂面")
        live = session.packet("framing-template-read", {"schema": "framing-template-read/1",
                                                        "boundaryId": ceiling["placement_id"]})
        result("X1_D07_SAVED_CEILING_REACHES_LIVE_R02_R03", bool(live.get("ok")),
               {"ceiling": ceiling, "liveRead": live,
                "liveSceneUnchanged": after == scene,
                "owner": "D07 / D63 saved snapshot; R02 PF-5 / PR #486",
                "reason": "D07 output is an isolated model package, not a live placement declaration."})
        for name in ["X1_R02_FINISH_PANEL_FILL_FROM_D07", "X1_R03_FRAMING_FROM_R02",
                     "X1_D16_SCHEDULE_FROM_FRAMING", "X1_R05_CUTTING_AND_PROCUREMENT"]:
            stages.append({"assertion": name, "status": "blocked",
                           "by": [row["assertion"] for row in stages if row["status"] == "gap"]})
        return {"scope": "full-flow audit plus separately labelled D07 probe", "stages": stages,
                "fullFlowComplete": False, "noModelPackageLoadedIntoLiveWorld": True}
    finally:
        session.close()


def existing_chain(source, args, out):
    """A deliberately separate local seam, never credited as an R13/PF-5 bridge."""
    session = Session(args.bridge, out)
    try:
        session.ok("reset")
        # Only the existing room INPUT is read. Oracle timbers/support answers
        # are never fed to the native generator or schedule/cutting modules.
        fixture_path = ROOT / "geometry-core/framing-template/oracle/oracle-golden.json"
        fixture_bytes = fixture_path.read_bytes()
        points = json.loads(fixture_bytes)["rooms"]["F4走道"]["room"]["outer"]
        bid = declaration(session, points, 2500)
        origin = [min(point[0] for point in points), min(point[1] for point in points)]
        ids = session.ok("newid 1")
        finish, fill, host, grid = ids["finishSurface"], ids["panelFill"], ids["placement"], ids["grid"]
        session.apply("engineering", [
            {"op": "publish-material", "value": {"id": "x1-board", "version": 1,
             "kind": "panel", "name": "X1 明選試驗板", "width": 915, "length": 1830, "thickness": "6"}},
            {"op": "put-parameter", "value": {"id": 90, "name": "X1 承接", "fields": [
                {"id": 1, "name": "X", "type": "dimension", "input": "8"}]}}])
        session.apply("panel-fill", [
            {"op": "put-finish-surface", "value": {"id": finish, "name": "X1 明選完成面",
             "boundaryId": bid, "frame": {"origin": [0, 0, 2500], "U": "+X", "V": "+Y", "N": "+Z"},
             "structureSide": 1, "obstacles": []}},
            {"op": "put-panel-fill", "value": {"id": fill, "finishSurfaceId": finish,
             "panel": {"id": "x1-board", "version": 1}, "lengthAlong": "v", "origin": origin,
             "gap": 2, "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}},
            {"op": "put-derived-placement", "value": {"id": host, "fillId": fill, "h": 33}}])
        session.ok("line grid %d on %d from-fill %d main-along v" % (grid, host, fill))
        before = session.ok("dump")["text"]
        read = session.packet("framing-template-read", {"schema": "framing-template-read/1", "boundaryId": bid})
        require(read.get("ok"), "X1_R03_READ_EXISTING_CHAIN", read)
        request = {"schema": "framing-template-generate/1", "expectedRevision": read["revision"],
                   "contextKey": read["contextKey"], "definitionFingerprint": read["definitionFingerprint"],
                   "boundaryId": bid, "on": bid, "existing": {"fillId": fill, "hostId": host, "gridId": grid},
                   "template": {"id": "flat-ceiling", "version": 1, "policyFingerprint": POLICY},
                   "parameters": PARAMETERS, "sources": {"panel": {"id": "x1-board", "version": 1},
                   "threshold": {"parameterId": 90, "fieldId": 1}},
                   "layout": {"corner": "min-min", "lengthAlong": "v"},
                   "material": {"boundary": "rc", "timber": "literal"}}
        pending = session.packet("framing-template-preview", request)
        require(pending.get("ok") and pending.get("preview", {}).get("valid"),
                "X1_R02_EXISTING_CHAIN_REACHES_R03", pending)
        require(session.ok("dump")["text"] == before, "X1_R03_PREVIEW_NO_WRITE")
        session.ok("framing-template-confirm %s %s" % (pending["preview"]["token"], pending["ownerKey"]))
        after = session.ok("dump")["text"]
        for prefix in ("finish-surface ", "panel-fill ", "derived-placement ", "grid "):
            old = [line for line in before.splitlines() if line.startswith(prefix)]
            new = [line for line in after.splitlines() if line.startswith(prefix)]
            require(old == new, "X1_R03_RETAINS_EXISTING_CHAIN", {"kind": prefix, "before": old, "after": new})
        references = session.ok("references")
        require(all(row["geometry"]["surface"] == host for row in references["timbers"]),
                "X1_R03_MEMBERS_USE_SELECTED_HOST")
        ref_path = out / "references.json"
        write_json(ref_path, references)
        procurement = node("procurement", out / "procurement.json", references=ref_path, surface=host)
        (out / "framed.scene").write_text(after, encoding="utf-8")
        session.ok("line undo")
        require(session.ok("dump")["text"] == before, "X1_R03_ONE_UNDO_RESTORES_CHAIN")
        session.ok("line redo")
        require(session.ok("dump")["text"] == after, "X1_R03_ONE_REDO_RESTORES_MEMBERS")
        print("PASS X1_R02_R03_D16_R05_LOCAL_SEAM", flush=True)
        return {"status": "passed", "fullFlowComplete": False,
                "independentSetup": "separate existing F4 room input; not the PDF room and not adopted from D07",
                "fixture": {"path": str(fixture_path.relative_to(ROOT)), "sha256": sha(fixture_bytes),
                            "selectedInput": "rooms.F4走道.room.outer", "points": points},
                "manualFinishElevationMm": 2500, "rcState": "explicit local fixture only; R13 unknown",
                "ids": {"boundaryId": bid, "on": bid, "finishSurfaceId": finish,
                        "fillId": fill, "hostId": host, "gridId": grid},
                "members": len(procurement["schedule"]["rows"]), "procurement": procurement["procurement"]}
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", required=True, type=Path)
    parser.add_argument("--model-base", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--mode", choices=("audit", "existing-chain", "all"), default="all")
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "x1-pdf-to-procurement-audit/1", "base": BASE, "mode": args.mode,
              "startedAt": datetime.now(timezone.utc).isoformat(),
              "chromiumRun": False, "fullFlowComplete": False, "binaries": {}, "errors": [], "files": {}}
    exit_code = 1
    try:
        paths = [Path(__file__).resolve(), ROOT / "tests/diagnostics/x1_workflow_values.mjs"]
        if args.mode in ("audit", "all"):
            paths.append(ROOT / "geometry-web/space_modeling.py")
        for path in paths:
            data = path.read_bytes()
            report["files"][str(path.relative_to(ROOT))] = {"bytes": len(data), "sha256": sha(data)}
        required_binaries = [("bridge", args.bridge)]
        if args.mode in ("audit", "all"):
            required_binaries.append(("model-base", args.model_base))
        for name, executable in required_binaries:
            info = binaries.inspect_one(binaries.BY_NAME[name], path=executable)
            require(info.state == "fresh", "X1_ENVIRONMENT_FRESH_BINARY", {"name": name, "state": info.state, "reason": info.reason})
            report["binaries"][name] = {"path": str(executable.resolve()), "sha256": sha(executable.read_bytes()),
                                        "bytes": executable.stat().st_size, "state": info.state}
        source = node("source", args.out / "source.json")
        report["source"] = {"pdf": source["pdf"]["fixture"], "sha256": source["pdf"]["sha256"],
                            "reviewedRoom": source["reviewedRoom"], "calibration": source["calibration"]}
        if args.mode in ("audit", "all"):
            directory = args.out / "audit"
            directory.mkdir()
            report["audit"] = audit(source, args, directory)
        if args.mode in ("existing-chain", "all"):
            directory = args.out / "existing-chain"
            directory.mkdir()
            report["existingChain"] = existing_chain(source, args, directory)
        exit_code = 0 if args.mode == "existing-chain" else 1
    except Exception as error:
        report["errors"].append({"type": type(error).__name__, "message": str(error)})
        print(type(error).__name__ + ": " + str(error), file=sys.stderr, flush=True)
        exit_code = 2 if "X1_ENVIRONMENT_" in str(error) else 1
    finally:
        report["exitCode"] = exit_code
        report["finishedAt"] = datetime.now(timezone.utc).isoformat()
        report["acceptance"] = False
        write_json(args.out / "report.json", report)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
