#!/usr/bin/env python3
"""Diagnostic red regression for I14/L1 canvas placement retention on undo.

Only public bridge transactions/commands create this case. No World byte,
capacity constant, golden file, or evaluator is replaced by the test.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests._bridge import BridgeSession
from tests.test_assembly_rules import binding, rule
from tests.test_parameters_core import card


def checked(reply, label):
    if reply.get("ok") is not True:
        raise AssertionError("SETUP:" + label + ":" + json.dumps(reply, ensure_ascii=False))
    return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with BridgeSession(args.bridge, cwd=args.output_dir) as session:
        checked(session.command("reset"), "reset")
        revision = checked(session.command("assembly-read"), "assembly-read")["revision"]
        operations = [card(identifier) for identifier in range(1, 65)]
        operations += [{"op": "publish-rule", "value": rule(identifier)} for identifier in range(1, 33)]
        operations += [{"op": "create-binding", "value": binding(identifier=identifier)}
                       for identifier in range(1, 65)]
        request = args.output_dir / "targets.json"
        request.write_text(json.dumps({"schema": "assembly-transaction/1", "expectedRevision": revision,
                                       "operations": operations}, ensure_ascii=False) + "\n", encoding="utf-8")
        pending = checked(session.command("assembly-preview " + str(request)), "assembly-preview")
        if not pending["preview"]["valid"]:
            raise AssertionError("SETUP:assembly-preview-invalid:" + json.dumps(pending, ensure_ascii=False))
        checked(session.command("assembly-confirm " + str(pending["preview"]["token"])), "assembly-confirm")
        targets = [(kind, i) for kind, count in (("parameter", 64), ("assembly-rule", 32),
                                                ("assembly-binding", 64)) for i in range(1, count + 1)]
        for identifier in range(1, 33):
            checked(session.line(f"column {identifier} at {identifier * 1000} 0 size 100 100 z 0 3000"), "column")
            targets.append(("column", identifier))
        for identifier in range(1, 22):
            checked(session.line(f"beam {identifier} along x from 0 to 100 at {identifier * 1000} width 100 depth 100 top 3000"), "beam")
            targets.append(("beam", identifier))
        if len(targets) != 213 or targets[-1] != ("beam", 21):
            raise AssertionError("SETUP:target-count")
        for offset, (kind, identifier) in enumerate(targets[:-1], 1):
            checked(session.line(f"canvas-pos {kind} {identifier} {offset} {-offset}"), "initial-canvas-position")
        before = checked(session.command("dump"), "dump-before")["text"]
        (args.output_dir / "before.scene").write_text(before, encoding="utf-8")
        checked(session.line("delete column 1"), "delete-positioned-column")
        checked(session.line("canvas-pos beam 21 777 888"), "new-live-position")
        current = checked(session.command("dump"), "dump-current")["text"]
        (args.output_dir / "before-undo.scene").write_text(current, encoding="utf-8")
        if "canvas-pos beam 21 777 888\n" not in current:
            raise AssertionError("SETUP:live-position-not-present")
        undone = checked(session.line("undo"), "undo")
        after = checked(session.command("dump"), "dump-after")["text"]
        (args.output_dir / "after-undo.scene").write_text(after, encoding="utf-8")
        count = lambda text: sum(line.startswith("canvas-pos ") for line in text.splitlines())
        record = {"schema": "capacity-audit-history/1", "target_objects": len(targets),
                  "canvas_count_before_delete": count(before),
                  "canvas_count_before_undo": count(current), "canvas_count_after_undo": count(after),
                  "undo_reply": undone,
                  "restored_column_present": any(line.startswith("column 1 ") for line in after.splitlines()),
                  "live_beam_position_preserved": "canvas-pos beam 21 777 888\n" in after}
        (args.output_dir / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(record, ensure_ascii=False), flush=True)
        if not record["restored_column_present"]:
            raise AssertionError("SETUP:undo-did-not-restore-column")
        if not record["live_beam_position_preserved"]:
            raise AssertionError("ASSERT:V1_CANVAS_UNDO_PRESERVES_LIVE_POSITION")
    return 0


if __name__ == "__main__":
    sys.exit(main())
