#!/usr/bin/env python3
"""Unblind, apply the pre-registered pruning rule, print the scorecard as JSON."""
import json, statistics
from pathlib import Path
H = Path(__file__).resolve().parent; RUNS = H.parent / "runs"
key = json.loads((H / "key.json").read_text())
rows = []
for k in key:
    s = json.loads((RUNS / k["id"] / "score.json").read_text(encoding="utf-8"))
    rows.append({**k, "total": s["total"], "auto": s["probes"]["auto"], "judge": s["judge"],
                 "opened": s["audit"]["watched_opened"], "cost": s["audit"]["result"].get("cost_usd"),
                 "turns": s["audit"]["result"].get("turns"), "denials": len(s["audit"]["result"].get("denials") or []),
                 "root_sha": s["audit"]["root_instruction_sha256"], "root_bytes": s["audit"]["root_instruction_bytes"],
                 "init": s["audit"]["init"]})
med = {c: {t: statistics.median([r["total"] for r in rows if r["cond"] == c and r["task"] == t]) for t in ("T1", "T2")} for c in "ABC"}
cond_score = {c: med[c]["T1"] + med[c]["T2"] for c in "ABC"}
size = {c: next(r["root_bytes"] for r in rows if r["cond"] == c) for c in "ABC"}
def survivor(big, small): return big if cond_score[big] - cond_score[small] >= 2 else small
first = survivor("A", "B"); final = survivor(first, "C")
print(json.dumps({"rows": rows, "median": med, "condition_score": cond_score, "root_bytes": size,
                  "A_vs_B": first, "winner": final}, ensure_ascii=False, indent=1))
