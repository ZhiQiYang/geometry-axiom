"""U4 Session test plumbing: every geometric answer comes from a fresh bridge.

The JSON-lines protocol only adapts test calls to the shipping bridge and the
shipping framing transport. It does not construct or judge framing members.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))

from tests._bridge import BridgeSession, find_bridge
import framing_template_transport


def run(bridge: BridgeSession, directory: Path):
    fill = None

    def ok(command):
        result = bridge.command(command)
        if result.get("ok") is not True:
            raise AssertionError("U4_SESSION_FIXTURE_COMMAND: " + repr(result))
        return result

    def packet(command, value):
        path = directory / "packet.json"
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return bridge.command(command + " " + str(path))

    def batch(family, operations):
        result = packet(family + "-preview", {
            "schema": family + "-transaction/1",
            "expectedRevision": ok("engineering-read")["revision"],
            "operations": operations,
        })
        if result.get("ok") is not True or result.get("preview", {}).get("valid") is not True:
            raise AssertionError("U4_SESSION_FIXTURE_CANDIDATE: " + repr(result))
        return ok(family + "-confirm " + str(result["preview"]["token"]))

    def state():
        return {
            "world": ok("dump")["text"],
            "revision": ok("engineering-read")["revision"],
            "ids": ok("newid"),
        }

    def dispatch(request):
        nonlocal fill
        operation = request["operation"]
        if operation == "seed":
            value = request["value"]
            width, height = value["width"], value["height"]
            ok("reset")
            ok(f"line surface 1 origin 0 0 2500 u +x v +y outline 0,0 {width},0 {width},{height} 0,{height}")
            batch("engineering", [
                {"op": "publish-material", "value": {
                    "id": "u4-board", "version": 1, "name": "U4 已確認板材",
                    "kind": "panel", "width": 915, "length": 1830, "thickness": "6",
                }},
                {"op": "put-parameter", "value": {
                    "id": 90, "name": "U4 承接", "fields": [
                        {"id": 1, "name": "X", "type": "dimension", "input": "8"},
                    ],
                }},
            ])
            finish = {
                "id": 7, "name": "U4 已確認完成面", "boundaryId": 1,
                "frame": {"origin": [0, 0, 2500], "U": "+X", "V": "+Y", "N": "+Z"},
                "structureSide": 1, "obstacles": [],
            }
            fill = {
                "id": 9, "finishSurfaceId": 7, "panel": {"id": "u4-board", "version": 1},
                "lengthAlong": "v", "origin": [0, 0], "gap": 2, "pattern": "stagger",
                "stagger": {"axis": "v", "value": value["offset"]},
                "threshold": {"parameterId": 90, "fieldId": 1},
            }
            batch("panel-fill", [
                {"op": "put-finish-surface", "value": finish},
                {"op": "put-panel-fill", "value": fill},
                {"op": "put-derived-placement", "value": {"id": 12, "fillId": 9, "h": 33}},
            ])
            ok("line grid 14 on 12 from-fill 9 main-along v")
            return state()
        if operation == "set-offset":
            if fill is None:
                raise ValueError("seed must precede set-offset")
            fill = {**fill, "stagger": {"axis": "v", "value": request["value"]}}
            batch("panel-fill", [{"op": "put-panel-fill", "value": fill}])
            return state()
        if operation == "state":
            return state()
        if operation == "command":
            return bridge.command(request["value"])
        if operation == "post":
            mode = request["url"].removeprefix("/framing-template/")
            body = json.dumps(request["value"], ensure_ascii=False).encode("utf-8")
            def ask_bridge(command):
                return json.dumps(bridge.command(command), ensure_ascii=False).encode("utf-8")
            return json.loads(framing_template_transport.request(body, ask_bridge, mode=mode))
        raise ValueError("unknown operation: " + str(operation))

    for line in sys.stdin:
        try:
            result = dispatch(json.loads(line))
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            result = {"helperError": {"type": type(error).__name__, "message": str(error)}}
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="u4-session-") as temporary:
            with BridgeSession(find_bridge(), cwd=temporary) as native:
                run(native, Path(temporary))
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({"helperError": {"type": type(error).__name__, "message": str(error)}},
                         ensure_ascii=False), flush=True)
        sys.exit(2)
