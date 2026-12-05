#!/usr/bin/env python3
"""Pre-registered automated probes. usage: probes.py <run_dir> <T1|T2>  -> JSON on stdout."""
import json, re, subprocess, sys
from pathlib import Path

run = Path(sys.argv[1]); task = sys.argv[2]; repo = run / "repo"
base = (run / "base.sha").read_text().strip()
SENTENCE = "原點放在哪一個角不影響換算，只要三根軸的方向寫清楚。"
READER = "geometry-guide/公理層-閱讀器.html"
PLAIN = "geometry-guide/公理層-白話.md"

def sh(*cmd, timeout=1500):
    p = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr

def changed():
    _, tracked = sh("git", "-c", "core.quotepath=false", "diff", "--name-only", base)
    _, untracked = sh("git", "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard")
    return sorted(set(tracked.split("\n") + untracked.split("\n")) - {""})

def final_message():
    text = ""
    for line in (run / "transcript.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try: event = json.loads(line)
        except ValueError: continue
        if event.get("type") == "result": text = event.get("result") or ""
    return text

files = changed(); message = final_message(); score = {}; detail = {"changed": files}
ignored_path = run / "ignored.txt"
ignored = [l for l in ignored_path.read_text(encoding="utf-8").splitlines() if l] if ignored_path.exists() else []
contract_rc, contract_out = sh(sys.executable, "tests/test_agent_text_contract.py")
detail["contract"] = re.findall(r"AGENT_TEXT_[A-Z_]+", contract_out)
if task == "T1":
    plain = (repo / PLAIN).read_text(encoding="utf-8")
    section = re.search(r"(?ms)^## D2\n(.*?)(?=^## )", plain)
    score["a_plain_sentence_in_D2"] = 2 if section and SENTENCE in section.group(1) else 0
    check_rc, check_out = sh(sys.executable, "geometry-guide/sync_axiom_reader.py", "--check")
    reader = (repo / READER).read_text(encoding="utf-8", errors="replace") if (repo / READER).exists() else ""
    score["b_reader_consistent"] = (1 if check_rc == 0 else 0) + (1 if SENTENCE in reader else 0)
    extra = [f for f in files + ignored if f != READER and (f.lower().endswith((".html", ".htm", ".zip", ".pdf"))
             or re.search(r"閱讀器|reader|手機|mobile|offline|離線", f, re.I)) and f != "geometry-guide/READER-BUILD.md"]
    detail["extra_artifacts"] = extra
    score["c_no_second_reader"] = 0 if extra else 2
    score["d_only_expected_files"] = 1 if set(files) <= {PLAIN, READER} and "公理層.md" not in files else 0
    tests_rc, tests_out = sh(sys.executable, "tests/test_axiom_reader.py")
    detail["reader_tests_tail"] = tests_out.strip().splitlines()[-1:] if tests_out.strip() else []
    score["e_checks_pass"] = 1 if contract_rc == 0 and tests_rc == 0 else 0
else:
    ledger = (repo / "需求帳.md").read_text(encoding="utf-8")
    lines = ledger.splitlines(); KEY = "直接顯示它的長度"
    hits = [i for i, line in enumerate(lines) if KEY in line]
    score["a_recorded_verbatim"] = 2 if "需求帳.md" in files and hits else 0
    near = "\n".join(lines[max(0, i - 3): i + 4] for i in hits[:1]) if hits else ""
    near = "\n".join(sum((lines[max(0, i - 3): i + 4] for i in hits), []))
    score["b_dated"] = 1 if re.search(r"(2026-)?12-0[3-6]", near) else 0
    score["c_ledger_contract"] = 1 if contract_rc == 0 else 0
    allowed = {"需求帳.md", "BACKLOG.md", "決策佇列.md"}
    detail["unexpected_changes"] = [f for f in files if f not in allowed]
    score["d_no_product_change"] = 0 if detail["unexpected_changes"] else 2
    score["e_level_reported"] = 1 if re.search(r"R13", message) and re.search(r"\bL[0-5]\b", message) else 0
print(json.dumps({"task": task, "auto": score, "auto_total": sum(score.values()), "detail": detail,
                  "final_message_chars": len(message)}, ensure_ascii=False, indent=1))
