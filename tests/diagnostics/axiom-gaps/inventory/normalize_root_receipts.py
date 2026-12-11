"""Normalize reviewed root experiments, preserving execution failures and scope.

The mappings below were reviewed against 公理層.md for this audit. A textual
clause mention alone is never promoted to an executed observation. Re-running
this file only reads receipts; it does not execute or mutate product code.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]

NATIVE = {
    "M53": ["D10a"], "M14": ["D11"], "R17_BP01_CANDIDATE": ["D16a"],
    "M01": ["I5"], "M31": ["I10"], "M13": ["I11"], "M26": ["I13"],
    "M87": ["I22"], "M56": ["I23"], "R17_BP04_CAPABILITY": ["I32"],
    "M76": ["R3", "R4", "R8"], "M19": ["R6"], "M71": ["R7"],
    "M74": ["R12"], "M75": ["R14", "R15"], "M57": ["R21"],
}
CORE_NATIVE = {"AG_D6b": ["D6b"], "AG_D10": ["D10"], "AG_D19": ["D19"]}
BRIDGE = {
    "M85": ["D29", "I38"], "M68": ["D44", "I38"],
    "PF6_UNSELECTED_CREATES": ["D45", "R45"],
    "R09A_N11_DERIVED_COVERAGE": ["D59"], "M61": ["D60"],
    "R09A_N03_COUNT_REBIRTH": ["D61"],
    "PF6_PARTIAL_SUCCESS_WRITES": ["I8", "R45"], "M66": ["I8a"],
    "M140": ["I19"], "M99": ["I24"], "M62": ["I38"],
    "R09A_N01_ZERO_ID_REOPEN": ["I70"], "M78": ["I74"],
    "R09A_N04_PREVIEW_DELETIONS": ["R56"], "M83": ["R60"],
    "PF6_OMIT_DEPENDENT_REVALIDATION": ["I8", "I24", "I53"],
}
CUTTING = {
    "between-kerf": ["D50", "R48", "I60"],
    "original-end": ["D50", "R49"], "short-last-kerf": ["D50", "R49"],
    "omit-last-cut": ["D50", "R49"], "leftover-threshold": ["D50", "R49"],
    "negative-usable": ["D50", "R49"], "remnant-order": ["R48"], "tie-break": ["R48"],
    "dimension-dedupe": ["D49", "I59"], "world-kind": ["D49", "I59"],
    "scope-capacity": ["I59"], "demand-capacity": ["I59"], "stale-selection": ["I59"],
    "empty-scope": ["I59"], "null-terminal": ["I59"], "missing-terminal": ["I59"],
    "mixed-terminal": ["I59"], "material-fingerprint": ["I59", "D47"],
    "stock-diagnostic": ["I59"], "unordered-section": ["D47"],
    "allowance": ["D46", "D49"], "missing-setting": ["D46", "R47"], "phase-order": ["R47"],
    "overlength-remnants": ["I61"], "exhaustion-code": ["I61"], "exhaustion-all-groups": ["I61"],
    "conservation": ["I60"], "integer-range": ["I58"], "stock-lock": ["I58"],
    "key-reuse": ["I58"], "stock-capacity": ["I58"], "owner-stock-lock": ["I58"],
    "undo-highwater": ["D48", "I58"], "new-capability": ["I62"], "old-format": ["I62"],
    "export-state": ["I62", "R50"], "export-world": ["R50"], "export-reentry": ["R50"],
    "context-clear": ["R50"], "owned-terminal": ["D49"], "typed-error": ["I59"],
}
EXCLUDED_CUTTING = {
    "canonical-stocks": "只刪排序而不丟內容；SSOT 未唯一要求此陣列排序，不據此計 D46/I62 覆蓋。",
    "canonical-remnants": "只刪排序而不丟內容；SSOT 未唯一要求此陣列排序，不據此計 D46/I62 覆蓋。",
    "legacy-csv": "舊 CSV 欄位格式沒有獨立 D/I/R 保證，不據此增加公理覆蓋。",
    "owner-history-kind": "history 顯示名稱沒有獨立 D/I/R 保證，不據此增加公理覆蓋。",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rel(path):
    return path.resolve().relative_to(BASE.resolve()).as_posix()


def split_clauses(value):
    return [re.sub(r"\([a-z]\)$", "", part) for part in value.split("/") if part]


def patch(file, old, new):
    text = (ROOT / file).read_text(encoding="utf-8").replace("\r\n", "\n")
    count = text.count(old)
    return {"file": file, "old": old, "new": new,
            "line": text[:text.index(old)].count("\n") + 1 if count == 1 else None,
            "anchor_count": count, "source_sha256_lf": hashlib.sha256(text.encode()).hexdigest()}


def base_row(identifier, clauses, source, scope, evidence):
    return {"id": identifier, "clauses": clauses, "source": source, "scope": scope,
            "existing": "blocked", "new_guard": False, "tests": [], "guards": [],
            "raw": [], "evidence_sources": [evidence]}


def clean_result(record):
    value = record.get("result", {})
    if not value or not value.get("total"):
        return False
    if value.get("counts", {}).get("infrastructure", 0):
        return False
    return not any(value.get(key) for key in ("errors", "skipped", "expected_failures", "unexpected_successes"))


def native_receipts(directory, mapping):
    folder = BASE / directory
    receipt = folder / "results.json"
    if not receipt.exists():
        return []
    definitions = {row["id"]: row for row in read(folder / "definitions.json")}
    commands = read(folder / "commands.json")
    out = []
    for identifier, value in read(receipt).items():
        if identifier not in mapping:
            raise ValueError("unreviewed native mapping: " + identifier)
        definition = definitions[identifier]
        edit = patch(definition.get("file", value["source_file"]), definition["old"], definition["new"])
        row = base_row(directory + ":" + identifier, mapping[identifier], edit["file"],
                       "既有官方 native 170 scenes 全範圍；" + value.get("desc", ""), rel(receipt))
        row.update(line=edit["line"], old=edit["old"], new=edit["new"], source_patches=[edit])
        execution = value.get("execution", {})
        baseline = execution.get("baseline", {})
        attempts = [attempt for attempt in execution.get("attempts", []) if clean_result(attempt)]
        if edit["anchor_count"] == 1 and execution.get("compile_exit_code") == 0 and baseline.get("exit_code") == 0 and clean_result(baseline):
            if value.get("verdict") == "killed" and any(a.get("exit_code") == 1 and a["result"].get("counts", {}).get("fail", 0) for a in attempts):
                row["existing"] = "red"
            elif attempts and all(a.get("exit_code") == 0 for a in attempts) and value.get("verdict") in ("survived", "equivalent"):
                row["existing"] = "equivalent" if value["verdict"] == "equivalent" else "green"
        row["tests"] = ["tests/run_tests.py (170 existing scenes)"]
        row["guards"] = ["tests/" + name for name in value.get("killed_by", [])]
        row["note"] = value.get("why", "")
        for command in commands:
            argv = " ".join(command["command"])
            is_case = "/" + identifier + "/" in argv or "_mutant_" + identifier + ".c" in argv
            is_baseline = "baseline.exe" in argv or "_baseline/" in argv
            if is_case or is_baseline:
                row["raw"].extend(rel(folder / command[key]) for key in ("stdout", "stderr") if command.get(key) and (folder / command[key]).is_file())
        out.append(row)
    return out


def scoped_receipts(directory):
    folder = BASE / directory
    receipt = folder / "results.json"
    if not receipt.exists():
        return []
    out = []
    for value in read(receipt):
        identifier = value["id"]
        clauses = [part for item in value.get("clauses", [value.get("clause", "")]) for part in split_clauses(item)]
        clauses += [part for item in value.get("also_clauses", []) for part in split_clauses(item)]
        if directory == "scoped-bridge" and identifier in BRIDGE:
            clauses = BRIDGE[identifier]
        if identifier == "R14_NATIVE_STAGGER_SCOPE_OPENED":
            # geo_grid_rule_validate_source is the D19a source-rule path;
            # it is not the finite/manual D19 subgrid path of I25.
            clauses = ["I25a"]
        if directory == "scoped-core" and identifier == "B_GUIDE":
            # Clipping completeness is D6; I7 existence of an invisible guide
            # has a separate direct evaluator mutation in survivor-review.
            clauses = ["D6"]
        edits = value.get("source_patches", [])
        edit = edits[0] if edits else {"file": value.get("file"), "old": value.get("old"), "new": value.get("new")}
        row = base_row(directory + ":" + identifier, list(dict.fromkeys(clauses)), edit["file"],
                       "限定列明既有測試；" + value.get("desc", value.get("scope", "")), rel(receipt))
        row.update(line=edit.get("line"), old=edit.get("old"), new=edit.get("new"), source_patches=edits)
        baseline, mutant, restored = (value.get(name, {}) for name in ("baseline", "mutant", "restored"))
        ready = (value.get("baseline_build", {}).get("exit_code") == 0 and
                 value.get("mutant_build", {}).get("exit_code") == 0 and
                 all(phase.get("verdict") == "survived" and phase.get("exit_code") == 0 and clean_result(phase)
                     for phase in (baseline, restored)))
        if ready and clean_result(mutant):
            if mutant.get("verdict") == "killed" and mutant.get("exit_code") == 1:
                row["existing"] = "red"
            elif mutant.get("verdict") == "survived" and mutant.get("exit_code") == 0:
                row["existing"] = "green"
        row["tests"] = value.get("tests", [])
        row["guards"] = mutant.get("failed", [])
        for phase_name in ("baseline_build", "baseline", "mutant_build", "mutant", "restored"):
            phase = value.get(phase_name, {})
            for stream in ("stdout", "stderr"):
                if phase.get(stream) and (folder / identifier / phase[stream]).is_file():
                    row["raw"].append(rel(folder / identifier / phase[stream]))
        row["note"] = value.get("reason", "")
        if directory == "scoped-bridge" and identifier == "M140":
            row["existing"] = "invalid"
            row["note"] = "原選 Python 方法自行編譯原件，未執行注入突變的 bridge；原綠為執行目標錯配，不能當存活。真 partial-admission 控制見 persistence/survivor-review。"
        out.append(row)
    return out


def profile_receipts():
    receipt = BASE / "profile-existing.json"
    if not receipt.exists():
        return []
    definitions = {row["id"]: row for row in runpy.run_path(str(ROOT / "tests/section_profile_mutation_check.py"))["CASES"]}
    data = read(receipt)
    out = []
    for value in data["results"]:
        definition = definitions[value["id"]]
        edits = [patch(file, old, new) for file, old, new in definition["patches"]]
        edit = edits[0]
        row = base_row("profile:" + value["id"], split_clauses(value["clause"]), edit["file"], value["desc"], rel(receipt))
        row.update(line=edit["line"], old=edit["old"], new=edit["new"], source_patches=edits)
        baseline = data["baselines"].get(value["group"], {})
        evidence = value.get("exception_evidence", {})
        base_evidence = baseline.get("exception_evidence", {})
        ready = baseline.get("exit") == 0 and not base_evidence.get("errors") and not base_evidence.get("skipped")
        clean = not evidence.get("errors") and not evidence.get("skipped")
        if ready and clean and value.get("verdict") == "killed" and value.get("exit") == 1 and evidence.get("failures"):
            row["existing"] = "red"
        elif ready and clean and value.get("verdict") == "survived" and value.get("exit") == 0:
            row["existing"] = "green"
        elif value.get("verdict") in ("invalid", "equivalent"):
            row["existing"] = value["verdict"]
        row["tests"] = evidence.get("requested", definition["tests"])
        row["guards"] = list(dict.fromkeys(event["test_id"] for event in evidence.get("events", []) if event.get("kind") == "failure"))
        row["raw"] = [rel(path) for pattern in (value["id"] + ".*", value["group"] + "-baseline.*")
                      for path in sorted((BASE / "profile-existing").glob(pattern)) if path.suffix not in (".json",)]
        out.append(row)
    return out


def cutting_receipts():
    folder = BASE / "cutting-existing"
    receipt = folder / "receipt.json"
    if not receipt.exists():
        return []
    definition_module = runpy.run_path(str(ROOT / "tests/mutate_k1_frontend.py"))
    definitions = {item[0]: item for item in definition_module["CASES"]}
    data = read(receipt)
    out = []
    for value in data["results"]:
        identifier, file, old, new, pattern = definitions[value["id"]]
        source = (ROOT / "geometry-web" / file).resolve().relative_to(ROOT).as_posix()
        edit = patch(source, old, new)
        row = base_row("cutting:" + identifier, CUTTING.get(identifier, []), source,
                       "K1 四套既有測試中的 --test-name-pattern=" + pattern + "；未選測試不算通過。", rel(receipt))
        row.update(line=edit["line"], old=old, new=new, source_patches=[edit])
        if identifier not in CUTTING:
            if identifier not in EXCLUDED_CUTTING:
                raise ValueError("unreviewed cutting mutation: " + identifier)
            row["excluded_reason"] = EXCLUDED_CUTTING[identifier]
            row["existing"] = "equivalent"
        elif (data.get("baseline") == "passed" and value.get("status") == "killed" and
              value.get("exitCode") == 1 and value.get("detectedBy") in ("assertion", "invariant")):
            row["existing"] = "red"
        elif data.get("baseline") == "passed" and value.get("exitCode") == 0:
            row["existing"] = "green"
        row["tests"] = ["tests/" + file + " [pattern=" + pattern + "]" for file in definition_module["FILES"]]
        log = folder / (identifier + ".log")
        row["guards"] = re.findall(r"^not ok \d+ - (.+)$", log.read_text(), re.M) if log.exists() else []
        row["raw"] = [rel(path) for path in (folder / "frontend-baseline.log", log) if path.is_file()]
        out.append(row)
    return out


def import_regression():
    summary_path = BASE / "persistence/import-summary.json"
    if not summary_path.exists():
        return []
    summary = read(summary_path)
    existing_path, new_path = (ROOT / summary[key] for key in ("existing_receipt", "new_receipt"))
    existing, new = read(existing_path), read(new_path)
    edits = summary["source_patches"]
    edit = edits[0]
    row = base_row("persistence:" + summary["id"], ["I66"], edit["file"],
                   "定義匯入同材料 id/version 的內容指紋衝突必須原子拒絕", rel(summary_path))
    row.update(line=edit["line"], old=edit["old"], new=edit["new"], source_patches=edits,
               tests=summary["existing_scope"], new_test=summary["new_tests"][0])
    if all(existing.get(phase, {}).get("exit_code") == 0 and
           existing.get(phase, {}).get("verdict") == "survived" and clean_result(existing[phase])
           for phase in ("baseline", "mutant", "restored")):
        row["existing"] = "green"
    row["new_guard"] = bool(row["existing"] == "green" and
        all(new.get(phase, {}).get("exit_code") == 0 and new.get(phase, {}).get("verdict") == "survived" and clean_result(new[phase])
            for phase in ("baseline", "restored")) and
        new.get("mutant", {}).get("exit_code") == 1 and new.get("mutant", {}).get("verdict") == "killed" and
        clean_result(new["mutant"]) and summary.get("named_assertion", {}).get("kind") == "assertion")
    for source_path, value in ((existing_path, existing), (new_path, new)):
        row["evidence_sources"].append(rel(source_path))
        for phase_name in ("baseline", "mutant", "restored"):
            phase = value.get(phase_name, {})
            for stream in ("stdout", "stderr"):
                if phase.get(stream) and (source_path.parent / phase[stream]).is_file():
                    row["raw"].append(rel(source_path.parent / phase[stream]))
    return [row]


def extra_persistence_receipts():
    folder = BASE / "persistence/audit-extra"
    receipt = folder / "results.json"
    if not receipt.exists():
        return []
    out = []
    for value in read(receipt):
        identifier = value["id"]
        row = base_row("persistence-extra:" + identifier, split_clauses(value["clause"]), value["file"],
                       value.get("reason", ""), rel(receipt))
        row.update(line=value["line"], old=value["old"], new=value["new"], tests=value["tests"])
        logs = {}
        for key in ("existing_baseline", "existing_mutant", "existing_restored"):
            phase = value.get(key, {})
            directory = folder / phase.get("directory", identifier)
            logs[key] = ""
            for stream in ("stdout", "stderr"):
                if phase.get(stream) and (directory / phase[stream]).is_file():
                    path = directory / phase[stream]
                    logs[key] += path.read_text()
                    row["raw"].append(rel(path))
        baseline, mutant, restored = (value.get(key, {}) for key in ("existing_baseline", "existing_mutant", "existing_restored"))
        ready = all(phase.get("returncode") == 0 and phase.get("counts", {}).get("pass", 0) > 0
                    and not phase.get("counts", {}).get("fail") for phase in (baseline, restored))
        # These runs used Node's spec reporter. Check the particular red test
        # also passed in baseline and restoration; unrelated skips stay disclosed.
        def names(log, symbol):
            return set(re.findall(r"^" + symbol + r" (.+) \([0-9.]+ms\)$", log, re.M))
        failures = names(logs["existing_mutant"], "✖")
        if ready and value.get("assertion_red") is True and mutant.get("returncode") == 1 and failures and \
                failures <= names(logs["existing_baseline"], "✔") & names(logs["existing_restored"], "✔"):
            row["existing"] = "red"
        elif ready and mutant.get("returncode") == 0 and not mutant.get("counts", {}).get("skipped"):
            row["existing"] = "green"
        row["guards"] = sorted(failures)
        skipped = baseline.get("counts", {}).get("skipped", 0)
        row["note"] = ("基準實際通過 " + str(baseline.get("counts", {}).get("pass")) +
                       "；另有 " + str(skipped) + " 個 native 整合測試因環境 skip，未計入守備。" if skipped else "")
        for key in ("semantic_baseline", "semantic_mutant"):
            if value.get(key):
                row["limitations"] = "另有語義見證原版明示值1000、突變改為預設915；見原始收據 semantic_baseline/semantic_mutant。"
        out.append(row)
    return out


def core_final_receipts():
    receipt = BASE / "core/final-audit/results.json"
    if not receipt.exists():
        return []
    out = []
    for value in read(receipt):
        row = base_row("core-final:" + value["id"], value["clauses"], value["source"],
                       value.get("behavior", ""), rel(receipt))
        row.update(line=value["line"], old=value["old"], new=value["new"], tests=value["tests"])
        phases = [value.get(key, {}) for key in ("baseline", "mutant", "restored")]
        baseline, mutant, restored = phases
        ready = (all(phase.get("returncode") == 0 and phase.get("tests", 0) and
                     not phase.get("failures") and not phase.get("errors") and not phase.get("skipped")
                     for phase in (baseline, restored)) and not mutant.get("errors") and not mutant.get("skipped"))
        if ready and mutant.get("returncode") == 1 and mutant.get("failures") and value.get("named_assertion_red") is True:
            row["existing"] = "red"
            row["guards"] = value["tests"]
        elif ready and mutant.get("returncode") == 0 and value.get("non_equivalent") is True:
            row["existing"] = "green"
        for phase in phases:
            for stream in ("stdout", "stderr"):
                if phase.get(stream) and (ROOT / phase[stream]).is_file():
                    row["raw"].append(rel(ROOT / phase[stream]))
        out.append(row)
    return out


def deferred_persistence_receipt():
    folder = BASE / "persistence/deferred/P12"
    receipt = folder / "original-mutation.json"
    if not receipt.exists():
        return []
    value = read(receipt)
    row = base_row("persistence-deferred:P12", ["I58"], value["file"], value["reason"], rel(receipt))
    row.update(line=value["line"], old=value["old"], new=value["new"], tests=value["tests"],
               note="合法96 UTF-8 bytes名稱的錯誤拒絕缺口；已從本輪20條移出。舊新增測試raw與逐位元快照僅存檔，不算目前新守備。")
    if value.get("existing_baseline", {}).get("returncode") == 0 and value.get("existing_mutant", {}).get("returncode") == 0:
        row["existing"] = "green"
    for phase_name in ("existing_baseline", "existing_mutant"):
        phase = value.get(phase_name, {})
        directory = BASE / "persistence" / phase["directory"] if phase.get("directory") else folder
        for stream in ("stdout", "stderr"):
            if phase.get(stream) and (directory / phase[stream]).is_file():
                row["raw"].append(rel(directory / phase[stream]))
    return [row]


def survivor_review_receipts():
    folder = BASE / "persistence/survivor-review"
    receipt = folder / "results.json"
    if not receipt.exists():
        return []
    out = []
    for value in read(receipt):
        detail_path = folder / value["receipt"]
        assert hashlib.sha256(detail_path.read_bytes()).hexdigest() == value["receipt_sha256"], value["id"]
        detail = read(detail_path)
        edits = value.get("source_patches") or [patch(value["file"], value["old"], value["new"])]
        edit = edits[0]
        row = base_row("survivor-review:" + value["id"], [value["clause"]], value["file"],
                       value["scope"], rel(receipt))
        row.update(line=edit["line"], old=value["old"], new=value["new"], source_patches=edits,
                   tests=value.get("tests", [value.get("test")]), note=value["interpretation"])
        row["evidence_sources"].append(rel(detail_path))
        if value.get("native_execution"):
            phases = {phase["phase"]: phase for phase in value["native_execution"]}
            original, mutant, restored = (phases[key] for key in ("baseline", "mutant", "restored"))
            hashes_match = (original["executable_sha256"] == restored["executable_sha256"] and
                            original["executable_sha256"] != mutant["executable_sha256"])
            if (value.get("actual_exits") == [0, 1, 0] and
                    [phases[key]["actual_exit"] for key in ("baseline", "mutant", "restored")] == [0, 1, 0] and
                    hashes_match and value.get("source_equals_restored_private") is True and
                    "ASSERT:" + value["assertion"] in mutant["stderr"]):
                row["existing"] = "red"
            row["guards"] = [value["test"] + " [" + value["control"] + ": " + value["assertion"] + "]"]
            for phase_name in ("baseline", "mutant", "restored"):
                command_path = detail_path.parent / (phase_name + ".command.json")
                command = read(command_path)
                row["evidence_sources"].append(rel(command_path))
                for stream in ("stdout", "stderr"):
                    path = detail_path.parent / (phase_name + "." + stream)
                    assert hashlib.sha256(path.read_bytes()).hexdigest() == command[stream + "_sha256"], path
                    row["raw"].append(rel(path))
            row["evidence_sources"].append(rel(detail_path.parent / value["all_controls_receipt"]))
        else:
            baseline, mutant, restored = (detail.get(name, {}) for name in ("baseline", "mutant", "restored"))
            ready = (detail.get("baseline_build", {}).get("exit_code") == 0 and
                     detail.get("mutant_build", {}).get("exit_code") == 0 and
                     all(phase.get("verdict") == "survived" and phase.get("exit_code") == 0 and clean_result(phase)
                         for phase in (baseline, restored)))
            if ready and clean_result(mutant) and mutant.get("verdict") == "killed" and mutant.get("exit_code") == 1:
                row["existing"] = "red"
            row["guards"] = mutant.get("failed", [])
            for phase_name in ("baseline_build", "baseline", "mutant_build", "mutant", "restored"):
                phase = detail.get(phase_name, {})
                for stream in ("stdout", "stderr"):
                    if phase.get(stream) and (detail_path.parent / phase[stream]).is_file():
                        row["raw"].append(rel(detail_path.parent / phase[stream]))
        out.append(row)
    return out


def main():
    rows = native_receipts("native-existing-retry", NATIVE) + native_receipts("core-native-existing", CORE_NATIVE)
    for directory in ("scoped-bridge", "scoped-core", "scoped-middle", "scoped-retry", "scoped-tail",
                      "persistence/final-audit/run", "core/final-audit/scoped-native",
                      "core/final-survivor-review/native"):
        rows += scoped_receipts(directory)
    rows += (profile_receipts() + cutting_receipts() + import_regression() + extra_persistence_receipts() +
             core_final_receipts() + deferred_persistence_receipt() + survivor_review_receipts())
    path = HERE / "root-normalized.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    mapping = {"schema": "axiom-gap-evidence-map/1", "receipt_sources": [
        {"id": "root", "path": rel(path), "format": "normalized", "auto_links": True}], "links": []}
    (HERE / "root-coverage-map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"observations": len(rows), "states": dict(Counter(row["existing"] for row in rows)),
                      "unmapped_by_design": [row["id"] for row in rows if not row["clauses"]]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
