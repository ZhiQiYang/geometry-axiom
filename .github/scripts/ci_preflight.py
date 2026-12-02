"""L6: supervised readiness hints; original acceptance gates remain mandatory."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import html
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
NAMES = ("native", "canvas", "mutation", "architecture")
WORKERS = (*NAMES, "declarations")
STATES = {"ready", "pending", "stale", "invalid", "unknown"}
PROBE_SECONDS = 45
NEXT = {
    "native": "以 Native suite measurement 量測所列 suite，再用 tests/native_registry.py --import-suite 採入。",
    "canvas": "以 Canvas section measurement 在真 Chromium 量測所列段，再用原 import-cost 採入。",
    "mutation": "以 Mutation evidence 真跑原裁判，再用 evidence_records.py adopt 採入完整原件。",
    "architecture": "以 Architecture evidence 跑原三命令，再用 evidence_architecture.py import 採入。",
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def declared_pending(root):
    """Hints only: malformed files never certify readiness or replace readers."""
    result = {"native": [], "canvas": [], "errors": []}
    for name, relative in (("native", "tests/suites.d"), ("canvas", "geometry-web/cdp_sections.d")):
        directory = root / relative
        try:
            if directory.is_symlink() or not directory.is_dir():
                raise ValueError("missing or linked declaration directory")
            for path in sorted(directory.iterdir()):
                if path.is_symlink() or not path.is_file() or path.suffix != ".json":
                    raise ValueError("unexpected declaration entry: " + str(path))
                data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
                if not isinstance(data, dict):
                    raise ValueError("declaration is not an object")
                if name == "native" and data.get("expected") == {"mode": "pending-ci-census"}:
                    value = data.get("name")
                    if not isinstance(value, str) or not value:
                        raise ValueError("missing native name")
                    result[name].append(value)
                if name == "canvas" and data.get("execution", {}).get("kind") in ("driver", "module") and data.get("cost") is None:
                    value = data.get("id")
                    if not isinstance(value, str) or not value:
                        raise ValueError("missing canvas ID")
                    result[name].append(value)
        except (ValueError, OSError, TypeError, AttributeError) as error:
            result["errors"].append(relative + ": " + str(error))
    return {key: sorted(set(value)) for key, value in result.items()}


def row(name, state, ids=(), message=""):
    return {"name": name, "state": state, "ids": sorted(set(ids)), "message": message}


def mutation_result(result):
    if (not isinstance(result, dict) or result.get("integrity_ok") is not True
            or type(result.get("strict_exit")) is not int
            or any(not isinstance(result.get(key), list) or
                   any(not isinstance(item, str) for item in result[key])
                   for key in ("rerun_ids", "blocking_ids"))):
        return row("mutation", "unknown", message="original plan shape is unconfirmed")
    if result["strict_exit"] == 0 and not result["rerun_ids"] and not result["blocking_ids"]:
        return row("mutation", "ready")
    if result["blocking_ids"]:
        return row("mutation", "invalid", result["blocking_ids"], "original plan reports blocking records")
    if result["rerun_ids"]:
        return row("mutation", "stale", result["rerun_ids"], "original plan requires execution")
    return row("mutation", "unknown", message="nonzero strict_exit without IDs")


def module(root, relative):
    name = "l6_probe_" + Path(relative).stem
    spec = importlib.util.spec_from_file_location(name, root / relative)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def unconfirmed_cause(error):
    pending, seen = [error], set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, (OSError, subprocess.SubprocessError)):
            return True
        pending.extend(value for value in (current.__cause__, current.__context__) if value is not None)
    return False


def probe(root, name):
    if name == "declarations":
        hints = declared_pending(root)
        return {**row(name, "unknown" if hints["errors"] else "ready"), "hints": hints}
    if name == "native":
        reader = module(root, "tests/native_registry.py")
        try:
            suites = reader.load_registry(root, allow_pending=True)
            pending = [suite["name"] for suite in suites
                       if suite["expected"] == {"mode": "pending-ci-census"}
                       or not (root / reader.COSTS / (reader.key(suite["name"]) + ".json")).is_file()]
            if pending:
                return row(name, "pending", pending)
            reader.timing_profile(root)
            return row(name, "ready")
        except ValueError as error:
            return row(name, "unknown" if unconfirmed_cause(error) else "invalid", message=str(error))
    if name == "canvas":
        code = """const R=require('./geometry-web/canvas_registry.js');
try {
  const value=R.load(process.cwd(),{allowCandidates:true});
  const ids=[...value.drivers,...value.extensions].filter(x=>!x.cost).map(x=>x.id);
  console.log(JSON.stringify({name:'canvas',state:ids.length?'pending':'ready',ids,message:''}));
} catch(error) {
  console.log(JSON.stringify({name:'canvas',state:'unknown',ids:[],message:String(error.stack||error)}));
}"""
        child = subprocess.run(["node", "-e", code], cwd=root, capture_output=True, text=True, check=True)
        return json.loads(child.stdout, object_pairs_hook=unique)
    if name == "mutation":
        return mutation_result(module(root, ".github/scripts/evidence_records.py").plan(root))
    if name == "architecture":
        reader = module(root, ".github/scripts/evidence_architecture.py")
        try:
            result = reader.check_store(root)
            return row(name, "ready", message=result["inputKey"])
        except reader.EvidenceError as error:
            return row(name, "stale" if error.code == "STALE" else "unknown", message=str(error))
    raise ValueError("unknown worker")


def valid_row(value, name):
    return (isinstance(value, dict) and value.get("name") == name and value.get("state") in STATES
            and isinstance(value.get("ids"), list) and all(isinstance(x, str) for x in value["ids"])
            and isinstance(value.get("message"), str))


def run_checks(root, out, commands=None, budget=PROBE_SECONDS):
    deadline = time.monotonic() + budget
    out.mkdir(parents=True, exist_ok=True)
    commands = commands if commands is not None else {
        name: [sys.executable, "-B", str(Path(__file__).resolve()), "--root", str(root), "--worker", name]
        for name in WORKERS}

    def run(name, argv):
        start, timed_out, child = time.monotonic(), False, None
        stdout, stderr, code = b"", b"", None
        try:
            child = subprocess.Popen(argv, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     start_new_session=(os.name == "posix"))
            try:
                stdout, stderr = child.communicate(timeout=max(.001, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out = True
                if os.name == "posix":
                    os.killpg(child.pid, signal.SIGKILL)
                else:
                    child.kill()
                stdout, stderr = child.communicate()
            code = child.returncode
            if timed_out or code != 0:
                value = row(name, "unknown", message="probe timeout" if timed_out else "probe exit " + str(code))
            else:
                value = json.loads(stdout, object_pairs_hook=unique)
                if not valid_row(value, name):
                    raise ValueError("worker returned an invalid result")
        except (OSError, ValueError, TypeError) as error:
            value = row(name, "unknown", message=str(error))
        (out / (name + ".stdout")).write_bytes(stdout)
        (out / (name + ".stderr")).write_bytes(stderr)
        (out / (name + ".process.json")).write_text(json.dumps({"argv": argv, "exit": code,
            "timed_out": timed_out, "elapsed_seconds": time.monotonic() - start}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return value

    with ThreadPoolExecutor(max_workers=len(WORKERS)) as pool:
        futures = [pool.submit(run, name, argv) for name, argv in commands.items()]
        return [future.result() for future in futures]


def summarize(rows, hints):
    checks = []
    for name in NAMES:
        selected = [value for value in rows if value.get("name") == name]
        checks.append(selected[0] if len(selected) == 1 and valid_row(selected[0], name)
                      else row(name, "unknown", message="missing, repeated or invalid worker result"))
    if any(value.get("name") not in NAMES for value in rows):
        checks.append(row("readiness", "unknown", message="unexpected worker result"))
    for name in ("native", "canvas"):
        if hints.get(name):
            checks.append(row(name, "pending", hints[name], "declaration hints; formal readers still required"))
    if hints.get("errors"):
        checks.append(row("declarations", "unknown", message="; ".join(hints["errors"])))
    blocked = any(value["state"] in {"pending", "stale", "invalid"} for value in checks)
    return {"schema": "geometry-ci-readiness/1", "acceptance": False, "original_gates_required": True,
            "probe_budget_seconds": PROBE_SECONDS, "blocked": blocked, "checks": checks,
            "status": "blocked" if blocked else "unconfirmed" if any(value["state"] == "unknown" for value in checks)
                      else "ready-for-formal-checks"}


def summarize_workers(rows):
    selected = [value for value in rows if value.get("name") == "declarations"]
    hints = selected[0].get("hints") if len(selected) == 1 else None
    if (not isinstance(hints, dict) or any(not isinstance(hints.get(key), list)
            or any(not isinstance(value, str) for value in hints[key]) for key in ("native", "canvas", "errors"))):
        hints = {"native": [], "canvas": [], "errors": ["declaration scan unconfirmed"]}
    return summarize([value for value in rows if value.get("name") != "declarations"], hints)


def safe(value):
    return html.escape(str(value).replace("`", "'").replace("\r", " ").replace("\n", " "))


def render(result):
    lines = ["## CI 前置狀態（不代表驗收通過）", "", "狀態：" + result["status"], ""]
    for value in result["checks"]:
        if value["state"] == "ready":
            continue
        detail = ", ".join(value["ids"]) or value["message"]
        lines.append("- **" + safe(value["name"]) + " / " + safe(value["state"]) + "**：" + safe(detail))
        if value["name"] in NEXT:
            lines.append("  " + NEXT[value["name"]])
    lines += ["", "已確認待量測／過期／無效時，先停止重複啟動矩陣；正式證據與完整覆蓋仍須通過。"
              if result["blocked"] else "未確認或讀取失敗不算通過；照跑原正式守門。",
              "45 秒是本次讀取工作的共用預算，不含 checkout、啟動、報告寫檔與自測。原有測試時限全部保留。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=Path("ci-readiness"))
    parser.add_argument("--worker", choices=WORKERS)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.worker:
        try:
            result = probe(root, args.worker)
        except Exception as error:
            result = row(args.worker, "unknown", message=type(error).__name__ + ": " + str(error))
        print(json.dumps(result, ensure_ascii=False))
        return 0
    start = time.monotonic()
    result = summarize_workers(run_checks(root, args.out))
    result["elapsed_seconds"] = time.monotonic() - start
    text = render(result)
    (args.out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.out / "summary.md").write_text(text, encoding="utf-8")
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(text)
    return int(result["blocked"])


if __name__ == "__main__":
    raise SystemExit(main())
