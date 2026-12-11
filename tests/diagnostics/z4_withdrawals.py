"""Z4 named source withdrawals, always in an isolated UI copy.

Requires main+T+P and a fresh official bridge. Each row runs green, withdraws
one real presenter/consumer statement, requires its named assertion (not a
process/import/timeout failure), restores the bytes and runs green again.
This does not edit the working tree, weaken an oracle or claim browser proof.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
MODULE = "geometry-web/refusal-messages.js"
REFERENCE = "geometry-web/reference-ui.js"
RULES = "geometry-web/grid-rule-lines.js"
CONTRACT = "tests/test_refusal_message_contract.js"


def run(command, env, target, expected, marker=None):
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                                text=True, encoding="utf-8", timeout=90)
    except subprocess.TimeoutExpired as error:
        raise AssertionError("Z4_WITHDRAWAL_TIMEOUT: " + str(command)) from error
    output = result.stdout + result.stderr
    record = {"command": command, "cwd": str(ROOT), "ui_root": env["GEOMETRY_Z4_UI_ROOT"],
              "exit_code": result.returncode, "seconds": round(time.monotonic()-started, 3),
              "timeout": False, "expected": expected, "required_assertion": marker}
    target.write_text(json.dumps(record, ensure_ascii=False) + "\n" + output, encoding="utf-8")
    assert result.returncode == expected, (target, record, output[-3000:])
    if marker:
        if "--test-reporter=tap" in command:
            failures = re.findall(r"^not ok[^\n]*\n\s+---\n(.*?)^\s+\.\.\.$", output, re.M | re.S)
            assert len(failures) == 1 and marker in failures[0], ("Z4_WITHDRAWAL_WRONG_ASSERTION", target, marker, failures)
            for field, value in (("failureType", "testCodeFailure"), ("code", "ERR_ASSERTION"), ("name", "AssertionError")):
                assert re.search(r"^  " + field + ": '" + value + "'$", failures[0], re.M), ("Z4_WITHDRAWAL_WRONG_ERROR_KIND", target, field)
        else:
            failures = re.findall(r"^AssertionError:[^\n]*", output, re.M)
            assert len(failures) == 1 and marker in failures[0], ("Z4_WITHDRAWAL_WRONG_ASSERTION", target, marker, failures)
        assert not re.search(r"(?:ImportError|ModuleNotFoundError|ReferenceError|SyntaxError|TypeError|ENOENT|ERR_MODULE_NOT_FOUND|FAILED \(errors=|^ERROR:)", output, re.M), ("Z4_WITHDRAWAL_UNRELATED_ERROR", target)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    assert output != ROOT and ROOT not in output.parents, "output must be outside the checkout"
    output.mkdir(parents=True, exist_ok=True)
    node = shutil.which("node")
    assert node, "Z4_NODE_REQUIRED"
    case_data = json.loads((ROOT / "tests/fixtures/z4_refusal_cases.json").read_text(encoding="utf-8"))
    assert len(case_data["cases"]) == 10
    mutations = []
    for i, case in enumerate(case_data["cases"], 1):
        code = case["code"]
        # Native code extraction and every consumer remain real. Withdraw only
        # the chosen explanation before its exact-match branches execute.
        mutations.append({"name": code, "path": MODULE,
            "old": "    // Only the native line wrapper is optional.",
            "new": f"    if(raw.includes('{code}'))return null;\n    // Only the native line wrapper is optional.",
            "test": f"RefusalDiagnostics.test_z4_{i:02d}_{code.lower()}",
            "marker": case["id"] + "_MESSAGE", "kind": "native-consumer"})
    mutations += [
        {"name":"reference-consumer", "path":REFERENCE,
         "old":"const explanation=diagnostics?.explain(raw,{command:preview.command,issue});",
         "new":"const explanation=null;", "test":"RefusalDiagnostics.test_z4_01_division_not_exact",
         "marker":"Z4_01_DIVISION_NOT_EXACT_MESSAGE", "kind":"native-consumer"},
        {"name":"query-consumer", "path":RULES,
         "old":"refusal?.text(query?.error,{systemId,ruleKey,cell})||query?.error",
         "new":"query?.error", "test":"RefusalDiagnostics.test_z4_09_selector_miss",
         "marker":"Z4_09_SELECTOR_MISS_MESSAGE", "kind":"native-consumer"},
        {"name":"manual-conflict-parent-label", "path":MODULE,
         "old":"父網格 ${match[4]}", "new":"父格 ${match[4]}",
         "marker":"Z4_MESSAGE_MANUAL_CONFLICT_PARENT", "kind":"contract"},
        {"name":"rule-overlap-scope-label", "path":MODULE,
         "old":"「每個主格」規則不能", "new":"全域規則不能",
         "marker":"Z4_MESSAGE_RULE_OVERLAP_SCOPE", "kind":"contract"},
        {"name":"live-query-consumer", "path":RULES,
         "old":"refusal?.explain(result.error,target)?refusal.text(result.error,target):`來源 ${source.id}／rule ${rule.ruleKey}：${result.error}`",
         "new":"`來源 ${source.id}／rule ${rule.ruleKey}：${result.error}`",
         "marker":"Z4_GRID_QUERY_PRESENTATION", "kind":"contract"},
        {"name":"live-query-message-separator", "path":RULES,
         "old":"const messageText=messages=>messages.join('\\n\\n');",
         "new":"const messageText=messages=>messages.join('；');",
         "marker":"Z4_GRID_QUERY_MESSAGE_BOUNDARY", "kind":"contract"},
        {"name":"workspace-hard-refusal-consumer", "path":"geometry-web/grid-system-workspace.js",
         "old":"window.GeometryRefusalMessages?.text(result.error,{command:line})||result.error",
         "new":"result.error",
         "marker":"Z4_WORKSPACE_HARD_REFUSAL_WHERE", "kind":"contract"},
        {"name":"raw-detail", "path":REFERENCE,
         "old":"實際：${raw}`;", "new":"實際：診斷原文已撤回`;",
         "test":"RefusalDiagnostics.test_z4_01_division_not_exact",
         "marker":"Z4_01_DIVISION_NOT_EXACT_RAW_DETAIL_PRESERVED", "kind":"native-consumer"},
        {"name":"exact-raw-whitespace", "path":MODULE,
         "old":"const native=raw.replace(/^line [0-9]+: /,''),target=contextOf(context);",
         "new":"const native=raw.trim().replace(/^line [0-9]+: /,''),target=contextOf(context);",
         "marker":"Z4_FALLBACK_EXPLAIN", "kind":"contract"},
        {"name":"context-ownership", "path":MODULE,
         "old":"const same=(target.systemId===null||target.systemId===source)&&(!target.ruleKey||target.ruleKey===rule);",
         "new":"const same=true;", "marker":"Z4_MESSAGE_NO_FOREIGN_CELL", "kind":"contract"},
        {"name":"sentinel-rule-zero", "path":MODULE,
         "old":"rule=positive(match[3]);", "new":"rule=match[3];",
         "marker":"Z4_MESSAGE_RULE_ZERO_SENTINEL", "kind":"contract"},
        {"name":"exact-large-count", "path":MODULE,
         "old":"完整查詢需要 ${match[1]} 格，超過本次上限 ${match[2]} 格。",
         "new":"完整查詢需要 ${Number(match[1])} 格，超過本次上限 ${Number(match[2])} 格。",
         "marker":"Z4_MESSAGE_EXACT_REQUIRED_COUNT", "kind":"contract"},
        {"name":"page-load-order", "path":"geometry-web/index.html",
         "old":"<script src=\"refusal-messages.js\"></script>\n", "new":"",
         "marker":"Z4_MESSAGE_LOAD_ORDER_ONCE", "kind":"contract"},
    ]
    sources = {}
    with tempfile.TemporaryDirectory(prefix="geometry-z4-withdraw-") as temporary:
        root = Path(temporary)
        (root / "geometry-web").mkdir()
        (root / "tests").mkdir()
        for source in sorted((ROOT / "geometry-web").glob("*.js")):
            shutil.copyfile(source, root / "geometry-web" / source.name)
        for name in ("geometry-web/index.html", CONTRACT, "tests/_model_update_dom.js", "geometry-app/application.js",
                     "geometry-templates/woodworking/frontend.js", "geometry-templates/woodworking/cutting.js",
                     "geometry-core/interval-allocation.js"):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)
        for path in root.rglob("*"):
            if path.is_file():
                sources[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        environment = {**os.environ, "GEOMETRY_Z4_UI_ROOT": str(root)}
        # Withdrawal logs are their own evidence; do not overwrite a normal
        # green run's native/presentation evidence directory from the parent.
        environment.pop("GEOMETRY_Z4_EVIDENCE_DIR", None)
        rows = []
        for mutation in mutations:
            path = root / mutation["path"]
            original = path.read_text(encoding="utf-8")
            assert original.count(mutation["old"]) == 1, ("Z4_MUTATION_ANCHOR", mutation["name"])
            command = ([sys.executable, "-B", str(ROOT / "tests/test_refusal_diagnostics.py"), mutation["test"]]
                       if mutation["kind"] == "native-consumer" else
                       [node, "--test", "--test-reporter=tap", str(root / CONTRACT)])
            stages = []
            try:
                for stage, expected in (("green-before", 0), ("withdrawn", 1), ("green-restored", 0)):
                    text = original.replace(mutation["old"], mutation["new"], 1) if stage == "withdrawn" else original
                    path.write_text(text, encoding="utf-8")
                    log = output / (mutation["name"] + "." + stage + ".log")
                    stages.append(run(command, environment, log, expected,
                                      mutation["marker"] if expected else None))
            finally:
                path.write_text(original, encoding="utf-8")
            row = {**mutation, "sequence": [r["exit_code"] for r in stages], "runs": stages}
            rows.append(row)
            print(json.dumps({"name": mutation["name"], "sequence": row["sequence"],
                              "assertion": mutation["marker"]}), flush=True)
        for name, digest in sources.items():
            assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, ("Z4_RESTORE_BYTES", name)
    result = {"schema": "z4-withdrawal-observations/1", "sourceFiles": sources,
              "cases": rows, "browserExecuted": False}
    (output / "withdrawals.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Z4_WITHDRAWALS_OK", len(rows), "all 0/1/0; isolated copies fully restored", flush=True)


if __name__ == "__main__":
    main()
