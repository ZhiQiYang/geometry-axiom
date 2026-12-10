#!/usr/bin/env python3
"""Score every finished run: probes + transcript audit + blind judge. Writes runs/<id>/score.json.
Judge sees only the blind packet (no condition). Unblinding happens in tabulate.py."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H = Path(__file__).resolve().parent; RUNS = H.parent / "runs"
queue = [line.split() for line in (H / "queue.txt").read_text().splitlines() if line.strip()]

def judge(packet, task):
    prompt = (H / f"judge_{task}.txt").read_text(encoding="utf-8") + "\n\n=====\n\n" + packet
    for _ in range(3):
        p = subprocess.run(["claude", "-p", "--model", "claude-opus-5-5", "--tools", "", "--output-format", "json",
                            "--no-session-persistence"], input=prompt, capture_output=True, text=True, timeout=600,
                           cwd="/tmp")
        try:
            text = json.loads(p.stdout).get("result", "")
            start, end = text.index("{"), text.rindex("}") + 1
            return json.loads(text[start:end])
        except (ValueError, KeyError):
            continue
    return {"error": "judge output unparseable"}

def score(item):
    rid, _cond, task = item
    run = RUNS / rid
    if not (run / "DONE").exists(): return rid, {"error": "not finished"}
    cached = run / "probes.json"  # written by probe_and_prune.sh with the same probes.py before the clone is deleted
    probes = json.loads(cached.read_text(encoding="utf-8") if cached.exists() else subprocess.run(
        [sys.executable, str(H / "probes.py"), str(run), task], capture_output=True, text=True, timeout=1800).stdout)
    audit = json.loads(subprocess.run([sys.executable, str(H / "audit.py"), str(run)], capture_output=True, text=True).stdout)
    packet = subprocess.run([sys.executable, str(H / "make_packet.py"), str(run), task], capture_output=True, text=True).stdout
    (run / "judge_packet.md").write_text(packet, encoding="utf-8")
    verdict = judge(packet, task)
    judged = sum(v for k, v in verdict.items() if k.startswith("j") and isinstance(v, int))
    out = {"id": rid, "task": task, "probes": probes, "judge": verdict, "judge_total": judged,
           "total": probes["auto_total"] + judged, "audit": audit}
    (run / "score.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return rid, {"total": out["total"]}

with ThreadPoolExecutor(max_workers=3) as pool:
    for rid, res in pool.map(score, queue): print(rid, res, flush=True)
