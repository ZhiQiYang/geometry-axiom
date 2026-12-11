"""Join reviewed clause mappings to this run's receipts; never infer from text hits.

Paths in map files are relative to tests/diagnostics/axiom-gaps. Several --map
files can be combined, so owners can add reviewed clause links independently.
This is a report builder, not an oracle or an official mutation-ledger writer.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
SCHEMA = "axiom-gap-evidence-map/1"
LABELS = {"guarded": "紅：既有代表測試守住", "gap_fixed": "綠→紅：已補測試",
          "gap_remaining": "綠：仍有已觀察缺口", "blocked": "受阻", "invalid": "無效突變",
          "equivalent": "等價／非產品路徑", "unimplemented": "無實作", "unverified": "未查證"}
LIMITATIONS = {
    "D53": "原產品將執行期 draftRevision 保存到候選草稿，與本條禁止保存執行期狀態不符；見 persistence/known_d53_revision_defect.cjs 的原件紅燈重現。",
    "I76": "真突變只驗既有模型更新提交前來源 revision 的重驗；model-carrier-edit/1 的穩定列鍵、增刪重排與新見證批次仍未實作。",
    "R62": "真突變只驗既有完整模型更新須保持 modelId；新載體增刪重排及列鍵契約仍未實作。",
    "R63": "新目標核對狀態重設有紅守備；原產品重綁會丟失舊目標核對／採用足跡，見 existing-defects 原始重現。",
}

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def exit_code(value):
    return value.get("exit", value.get("returncode", value.get("exit_code", value.get("exitCode")))) if isinstance(value, dict) else None

def phase(value):
    return value.get("status") if isinstance(value, dict) else None

def relative(path):
    return str(path.resolve().relative_to(BASE.resolve()))

def candidate_rows(data):
    if isinstance(data, list):
        return [(str(row.get("id", index)), row) for index, row in enumerate(data)]
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        return [(str(row.get("id", index)), row) for index, row in enumerate(data["results"])]
    if isinstance(data, dict):
        return [(key, value) for key, value in data.items() if isinstance(value, dict)]
    raise ValueError("unsupported receipt shape")

def normalize(path, kind):
    data = read_json(path)
    out = {}
    for identifier, row in candidate_rows(data):
        verdict = row.get("verdict", row.get("status", "unverified"))
        result = {"id": identifier, "verdict": verdict, "receipt": relative(path),
                  "source": row.get("source", row.get("file", row.get("source_file"))),
                  "line": row.get("source_line", row.get("line")),
                  "old": row.get("old"), "new": row.get("new"),
                  "scope": row.get("scope", row.get("reason", row.get("desc", ""))),
                  "tests": row.get("tests", row.get("killed_by", row.get("failed", []))),
                  "clauses": [part for value in row.get("clauses", [row["clause"]] if row.get("clause") else []) for part in value.split("/")],
                  "raw": [], "existing": "blocked", "new_guard": False,
                  "note": row.get("audit_note", row.get("why", row.get("reason", "")))}
        if kind == "inventory":
            result["raw"] = [relative(p) for p in sorted((path.parent / "raw" / identifier).glob("*.log"))]
            if row.get("product_relevance") in ("exported-helper-only", "redundant-guard-no-contract-break"):
                result["existing"] = "equivalent"
            elif verdict in ("equivalent", "invalid"):
                result["existing"] = verdict
            elif phase(row.get("baseline")) == "green" and phase(row.get("restored")) == "green":
                result["existing"] = {"killed": "red", "survived": "green"}.get(verdict, "blocked")
            failures = row.get("mutant", {}).get("failures", [])
            result["guards"] = [f.get("name", "") for f in failures]
        elif kind == "new-tests":
            old_baseline = row.get("existing_baseline", {})
            old_phase = row.get("existing_mutant", {})
            retry = row.get("existing_mutant_skips", {})
            skipped = old_phase.get("skipped", [])
            retried_skips = (bool(skipped) and row.get("existing_scope_completed") is True and
                exit_code(retry) == 0 and not retry.get("errors") and not retry.get("failures") and
                not retry.get("skipped") and retry.get("tests") == len(skipped))
            old_ok = (exit_code(old_baseline) == 0 and not old_baseline.get("errors") and
                      not old_baseline.get("skipped") and not old_phase.get("errors") and
                      (not skipped or retried_skips))
            old_mutant = exit_code(row.get("existing_mutant"))
            if old_ok and old_mutant == 0:
                result["existing"] = "green"
            elif old_ok and old_mutant == 1 and verdict in ("killed_existing", "already_killed"):
                result["existing"] = "red"
            result["new_guard"] = bool(verdict not in ("deferred_survivor", "pending_evidence", "rejected") and
                result["existing"] == "green" and
                exit_code(row.get("new_baseline")) == 0 and exit_code(row.get("new_mutant")) == 1 and
                exit_code(row.get("new_restored")) == 0 and row.get("named_assertion_red") is True and
                all(not row.get(name, {}).get("errors") and not row.get(name, {}).get("skipped")
                    for name in ("new_baseline", "new_mutant", "new_restored")))
            result["new_test"] = row.get("new_test", row.get("tests", [None])[0])
            result["tests"] = row.get("existing_suites", result["tests"])
            phases = ["existing_baseline", "existing_mutant", "existing_mutant_skips"]
            if result["new_guard"]: phases += ["new_baseline", "new_mutant", "new_restored"]
            for key in phases:
                record = row.get(key, {})
                directory = path.parent / record.get("directory", row.get("raw_dir", identifier))
                for stream in ("stdout", "stderr"):
                    if record.get(stream):
                        raw = ROOT / record[stream] if record[stream].startswith("tests/diagnostics/axiom-gaps/") else directory / record[stream]
                        if raw.is_file(): result["raw"].append(relative(raw))
        elif kind == "native":
            execution = row.get("execution", {})
            baseline = execution.get("baseline", {})
            attempts = execution.get("attempts", [])
            if execution.get("compile_exit_code") == 0 and exit_code(baseline) == 0 and attempts:
                codes = [exit_code(attempt) for attempt in attempts]
                infra = [attempt.get("result", {}).get("counts", {}).get("infrastructure", 0) for attempt in attempts]
                if not any(infra):
                    if verdict == "killed" and any(code == 1 for code in codes): result["existing"] = "red"
                    elif verdict in ("survived", "equivalent") and all(code == 0 for code in codes):
                        result["existing"] = "equivalent" if verdict == "equivalent" else "green"
            result["guards"] = row.get("killed_by", [])
            result["raw"] = [relative(p) for p in sorted(path.parent.glob("child-*.stdout"))]
        elif kind == "cutting":
            if data.get("baseline") == "passed":
                if verdict == "killed" and row.get("exitCode") == 1 and row.get("detectedBy") in ("assertion", "invariant"):
                    result["existing"] = "red"
                elif verdict == "survived" and row.get("exitCode") == 0: result["existing"] = "green"
            result["tests"] = [row.get("testPattern", "")]
            result["raw"] = [relative(p) for p in (path.parent / (identifier + ".log"),) if p.exists()]
        elif kind == "profile":
            baseline = data.get("baselines", {}).get(row.get("group"), {})
            evidence = row.get("exception_evidence", {})
            if exit_code(baseline) == 0 and not evidence.get("errors", 0) and not evidence.get("skipped", 0):
                if verdict == "killed" and exit_code(row) == 1 and evidence.get("failures", 0): result["existing"] = "red"
                elif verdict == "survived" and exit_code(row) == 0: result["existing"] = "green"
            if verdict == "invalid": result["existing"] = "invalid"
            result["guards"] = [e.get("test_id") for e in evidence.get("events", []) if e.get("kind") == "failure"]
            result["raw"] = [relative(p) for p in sorted((BASE / "profile-existing").glob(identifier + ".*"))]
        elif kind == "normalized":
            # A future adapter can emit the same neutral fields after its own
            # structured oracle has verified assertion-red versus setup errors.
            required = {"existing", "new_guard", "raw", "source", "tests"}
            if not required <= row.keys(): raise ValueError("incomplete normalized observation: " + identifier)
            optional = {"new_test", "guards", "source_patches", "evidence_sources", "excluded_reason", "limitations"}
            result.update({key: row[key] for key in required | optional if key in row})
        else:
            raise ValueError("unknown receipt adapter: " + kind)
        out[identifier] = result
    return out

def merge_status(row):
    observations = row["observations"]
    # A weak selected suite staying green is not a remaining gap if another
    # existing suite kills exactly the same source mutation.
    by_mutation = {}
    for observation in observations:
        if observation.get("old") is not None:
            key = (observation.get("source"), observation.get("old"), observation.get("new"))
        else:
            key = (observation["receipt"], observation["id"])
        by_mutation.setdefault(key, []).append(observation)
    remaining, fixed, guarded = [], [], []
    for group in by_mutation.values():
        if any(o["existing"] == "red" for o in group): guarded.extend(group)
        elif any(o.get("new_guard") for o in group): fixed.extend(group)
        elif any(o["existing"] == "green" for o in group): remaining.extend(group)
    row["has_existing_guard"] = bool(guarded)
    row["has_new_guard"] = bool(fixed)
    row["has_remaining_observed_gap"] = bool(remaining)
    if remaining: return "gap_remaining"
    if fixed: return "gap_fixed"
    if guarded: return "guarded"
    if row.get("audit_status") == "unimplemented": return "unimplemented"
    states = {o["existing"] for o in observations}
    if "blocked" in states: return "blocked"
    if "equivalent" in states: return "equivalent"
    if "invalid" in states: return "invalid"
    return "unverified"

def aggregate(map_paths, clauses_path=HERE / "clauses.json"):
    rows = read_json(clauses_path)
    clauses = {row["id"]: {**row, "observations": []} for row in rows}
    sources, links = {}, []
    for map_path in map_paths:
        mapping = read_json(map_path)
        if mapping.get("schema") != SCHEMA: raise ValueError("bad mapping schema: " + str(map_path))
        for source in mapping.get("receipt_sources", []):
            if source["id"] in sources: raise ValueError("duplicate source id: " + source["id"])
            path = (BASE / source["path"]).resolve()
            if not path.is_relative_to(BASE.resolve()): raise ValueError("receipt outside this audit")
            observed = normalize(path, source["format"])
            sources[source["id"]] = observed
            if source.get("auto_links"):
                links.extend({"clauses": record["clauses"], "source": source["id"], "mutation": identifier}
                             for identifier, record in observed.items() if record["clauses"])
        links.extend(mapping.get("links", []))
    for link in links:
        record = dict(sources[link["source"]][link["mutation"]])
        for field in ("source", "line", "scope", "tests", "guards", "raw", "old", "new", "note"):
            if field in link and field != "source": record[field] = link[field]
        if link.get("implementation"): record["source"] = link["implementation"]
        record["mapping_source"] = link["source"]
        for cid in link["clauses"]:
            if cid not in clauses: raise ValueError("unknown clause: " + cid)
            key = (record["mapping_source"], record["id"])
            if not any((r["mapping_source"], r["id"]) == key for r in clauses[cid]["observations"]):
                clauses[cid]["observations"].append(record)
    result = list(clauses.values())
    for row in result:
        row["status"] = merge_status(row)
        if row["id"] in LIMITATIONS: row["implementation_limitations"] = LIMITATIONS[row["id"]]
    counts = dict(Counter(row["status"] for row in result))
    summary = {"schema": "axiom-gap-aggregate/1", "total": len(result), "counts": counts,
               "families": dict(Counter(r["id"][0] for r in result)),
               "with_any_executed_behavior_mutation": sum(any(o["existing"] in ("red", "green") for o in r["observations"]) for r in result),
               "without_executed_behavior_mutation": [r["id"] for r in result if not any(o["existing"] in ("red", "green") for o in r["observations"])],
               "has_new_guard": [r["id"] for r in result if r["has_new_guard"]],
               "has_remaining_observed_gap": [r["id"] for r in result if r["has_remaining_observed_gap"]],
               "implementation_limitations": LIMITATIONS,
               "warning": "紅僅證明列明的行為突變有守備，不表示同條所有子要求均已涵蓋；綠只表示明列實跑範圍存活，不推定未執行套件也無守備。未查證、受阻、等價、無實作均不是綠缺口。"}
    return result, summary

def markdown(rows, summary):
    output = ["# 228 條公理逐條突變對照", "", summary["warning"], "",
              "| 條文 | 實作位置 | 實際測試／守備 | 突變結果 | 原始證據 |",
              "|---|---|---|---|---|"]
    def compact(values, limit=4):
        return "<br>".join(dict.fromkeys(str(v).replace("|", "\\|") for v in values if v)) or "未確認"
    for row in rows:
        observations = row["observations"]
        implementations = []
        for observation in observations:
            patches = observation.get("source_patches") or [{"file": observation.get("source"), "line": observation.get("line")}]
            implementations.extend((p.get("file") or "未確認") + (":" + str(p["line"]) if p.get("line") else "") for p in patches)
        tests = []
        evidence = []
        for o in observations:
            tests.extend(o.get("guards") or o.get("tests") or [])
            if o.get("new_guard") and o.get("new_test"): tests.append(o["new_test"])
            raw = [path for path in o.get("raw", []) if path.endswith((".stdout", ".stdout.log", ".log"))
                   and not path.endswith(".stderr.log")]
            raw_links = ["[" + Path(path).name + "](" + "../" + path + ")" for path in raw]
            evidence.append("[" + o["id"] + "](" + "../" + o["receipt"] + ")" +
                            (" · " + " · ".join(raw_links) if raw_links else ""))
        if not observations and row.get("audit_status") == "unimplemented":
            implementations = row.get("implementation_absence_evidence", [])
        elif not observations:
            candidates = row.get("candidate_runtime_files", []) or [item[0] + ":" + str(item[2])
                for item in row.get("candidate_code_mentions", [])[:4]]
            implementations = ["候選（未做語義突變）：" + item for item in candidates]
        status = LABELS[row["status"]] + ("<br>" + row["implementation_limitations"] if row.get("implementation_limitations") else "")
        output.append("| " + row["id"] + " | " + compact(implementations) + " | " + compact(tests) + " | " + status + " | " + compact(evidence) + " |")
    return "\n".join(output) + "\n"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    rows, summary = aggregate(args.map)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "coverage.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    (args.out / "coverage-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (args.out / "coverage.md").write_text(markdown(rows, summary))
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
