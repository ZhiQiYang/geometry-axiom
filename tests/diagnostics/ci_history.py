#!/usr/bin/env python3
"""只讀 CI 歷史取數；不用套件，不發重跑、不修改 repo。

取數：GH_TOKEN=... python3 ci_history.py collect --out /tmp/l6-history
重算：python3 ci_history.py summarize --out /tmp/l6-history
中位/P90 只用 API started_at/completed_at，成功與全部結束樣本分列。
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime as dt
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import urllib.request

REPO = "ZhiQiYang/geometry-axiom"
API = "https://api.github.com/repos/" + REPO
WORKFLOW = "Geometry integration"


def timestamp(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def duration(row):
    start, finish = timestamp(row.get("started_at")), timestamp(row.get("completed_at"))
    return (finish - start).total_seconds() if start and finish and finish >= start else None


def percentile90(values):
    values = sorted(values)
    return values[math.ceil(len(values) * .9) - 1] if values else None


def measurements(rows):
    values = [duration(row) for row in rows]
    values = [value for value in values if value is not None]
    return {"n": len(values), "median_seconds": statistics.median(values) if values else None,
            "p90_seconds": percentile90(values), "max_seconds": max(values) if values else None}


def first_failed_step(job):
    return next((step for step in sorted(job.get("steps", []), key=lambda s: s["number"])
                 if step.get("conclusion") in ("failure", "timed_out", "cancelled")), None)


def failed_step_log(job, raw):
    """用 API 時間窗隔離第一個失敗步驟；排除後續 upload 缺檔噪音。"""
    step = first_failed_step(job)
    if not step or not step.get("started_at") or not step.get("completed_at"):
        return raw
    start, end = timestamp(step["started_at"]), timestamp(step["completed_at"]) + dt.timedelta(seconds=1)
    result = []
    for line in raw.splitlines():
        field = line.split(" ", 1)[0]
        try:
            at = timestamp(field)
        except (ValueError, TypeError):
            continue
        if at and start <= at < end:
            result.append(line)
    return "\n".join(result)


def cdp_results(raw):
    for line in raw.splitlines():
        if " CDP_RESULT " not in line:
            continue
        try:
            value = json.loads(line.split(" CDP_RESULT ", 1)[1])
        except ValueError:
            continue
        yield value


def classify(job, raw):
    """保守分類；無明確證據不猜成產品錯誤或環境偶發。"""
    conclusion = job.get("conclusion")
    if conclusion in ("success", "skipped", "cancelled"):
        return {"category": conclusion, "reason": "GitHub API conclusion"}
    if conclusion == "timed_out":
        return {"category": "timeout", "reason": "GitHub API timed_out"}
    if not raw:
        return {"category": "unconfirmed", "reason": "無可讀 log"}
    first = first_failed_step(job) or {}
    step = first.get("name", "")
    text = failed_step_log(job, raw)
    if step in ("Require registry contract success", "Require every original browser group and canvas shard to succeed"):
        return {"category": "downstream", "reason": step}
    for result in cdp_results(text):
        # 只接受正式結果的空段落證據；不靠一般 stderr 字串猜測。
        if (not result.get("completed") and result.get("fatal", "").startswith("no CDP")
                and result.get("sections") == {} and result.get("sectionOrder") == []
                and result.get("passedAssertions") == 0 and result.get("failedAssertions") == 0):
            return {"category": "environment", "reason": "CDP_RESULT: no CDP；零段落、零斷言"}
        if result.get("failedAssertions", 0) > 0:
            return {"category": "product_or_contract", "reason": "正式 CDP_RESULT: " + str(result.get("fatal") or result.get("sectionsFailed") or result.get("goldenCompare"))}
        if not result.get("completed") and result.get("fatal"):
            if "timed out" in result["fatal"].lower() or "timeout" in result["fatal"].lower():
                return {"category": "timeout", "reason": "段落開始後: " + result["fatal"]}
            return {"category": "product_or_contract", "reason": "正式 CDP_RESULT: " + result["fatal"]}
    timeout = re.search(r"(?im)^.*(?:timed out after \d+(?:\.\d+)? seconds|TimeoutExpired|exceeded the maximum execution time).*$", text)
    if timeout:
        return {"category": "timeout", "reason": timeout.group(0)}
    evidence = re.search(r'(?im)^.*(?:original strict mutation check failed|ARCHITECTURE[^\n]*(?:STALE|MISSING)|(?:Error:|rejected:)[^\n]*R386_(?:CANVAS_COST_RECEIPT_REQUIRED|NATIVE_EXACT_EXPECTED|NATIVE_PENDING|NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION)|pending-ci-census|EVIDENCE_RECORDS_REFUSED|"ok": false, "error": "STALE").*$', text)
    if not evidence and "registry migration rejected: R386_CHILD_FAILED:" in text:
        evidence = re.search(r"(?m)^\S+Z R386_CANVAS_COST_RECEIPT_REQUIRED: \S+$", text)
    if evidence:
        return {"category": "evidence_or_registry", "reason": evidence.group(0)}
    if step == "Verify complete disjoint actual execution" and re.search(r"缺少原始分片收據|missing|not found|no such file|incomplete", text, re.I):
        return {"category": "downstream", "reason": "缺少前置分片原件；需對同 attempt 根因核對"}
    actual = (re.search(r"(?m)^\S+Z FAIL[: ].*$", text) or
              re.search(r"(?im)^.*(?:AssertionError(?: \[ERR_ASSERTION\])?:|R378_MEASURED_RECEIPT_BUDGET|FAILED \((?:failures|errors)=|\s-\s.*\[(?:failure|error)\]|✖ failing tests:|預期數不符（tests/suites.d）|registry migration rejected:).*$", text))
    if actual:
        return {"category": "product_or_contract", "reason": actual.group(0)}
    return {"category": "unconfirmed", "reason": step + "：需人工讀 log；未把未知失敗認成偶發"}


def summarize(snapshot, logs):
    runs = {r["id"]: r for r in snapshot["runs"]}
    jobs = list({j["id"]: j for j in snapshot["jobs"]}.values())
    def latest(job):
        return job.get("_requested_attempt", job.get("run_attempt")) == runs[job["run_id"]]["run_attempt"]
    groups = collections.defaultdict(list)
    for job in jobs:
        groups[job["name"]].append(job)
    metrics = {}
    for name, rows in sorted(groups.items()):
        last = [row for row in rows if latest(row)]
        metrics[name] = {
            "all_attempts": measurements([row for row in rows if row.get("conclusion") not in ("cancelled", "skipped")]),
            "success_all_attempts": measurements([row for row in rows if row.get("conclusion") == "success"]),
            "latest_attempts": measurements([row for row in last if row.get("conclusion") not in ("cancelled", "skipped")]),
            "success_latest_attempts": measurements([row for row in last if row.get("conclusion") == "success"]),
            "conclusions_all_attempts": dict(collections.Counter(row.get("conclusion") for row in rows)),
        }
    failures = []
    for job in jobs:
        if job.get("conclusion") not in ("failure", "timed_out"):
            continue
        raw = logs.get(str(job["id"]), "")
        failures.append({"id": job["id"], "run_id": job["run_id"], "attempt": job.get("run_attempt"),
                         "name": job["name"], "url": job["html_url"], "seconds": duration(job),
                         "first_failed_step": first_failed_step(job), **classify(job, raw),
                         "log_sha256": hashlib.sha256(raw.encode()).hexdigest() if raw else None})
    retries = []
    for failure in failures:
        if (failure["category"] == "unconfirmed" and failure["name"] == "native complete coverage"
                and (failure["first_failed_step"] or {}).get("name") == "Verify complete disjoint actual execution"):
            predecessors = [j for j in jobs if j["run_id"] == failure["run_id"]
                            and j.get("run_attempt") == failure["attempt"]
                            and re.fullmatch(r"native \([1-6]/6\)", j["name"])
                            and j.get("conclusion") != "success"]
            if predecessors and "分片身分／規劃／真實退出不符" in logs.get(str(failure["id"]), ""):
                failure["category"] = "downstream"
                failure["reason"] = "同 attempt 有非成功 native 分片，完整覆蓋拒絕其非成功原件"
                failure["predecessor_job_ids"] = [j["id"] for j in predecessors]
    for run in runs.values():
        if run["run_attempt"] <= 1:
            continue
        for attempt in range(1, run["run_attempt"]):
            failed = [f for f in failures if f["run_id"] == run["id"] and f["attempt"] == attempt]
            retries.append({"run_id": run["id"], "from_attempt": attempt, "to_attempt": attempt + 1,
                            "categories": sorted({f["category"] for f in failed}),
                            "failed_job_ids": [f["id"] for f in failed],
                            "same_head": run["head_sha"], "url": run["html_url"]})
    return {"schema": "geometry-ci-history/1", "collected_at": snapshot["collected_at"],
            "scope": {"runs": len(runs), "attempts": sum(r["run_attempt"] for r in runs.values()),
                      "jobs": len(jobs), "first_created_at": min(r["created_at"] for r in runs.values()),
                      "last_created_at": max(r["created_at"] for r in runs.values()),
                      "percentile": "nearest-rank ceil(0.9*n); cancelled/skipped 不進耗時分母；成功另列"},
            "run_conclusions": dict(collections.Counter(r["conclusion"] for r in runs.values())),
            "jobs": metrics, "failure_categories": dict(collections.Counter(f["category"] for f in failures)),
            "failures": failures, "retry_transitions": retries}


def get_bytes(url):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "geometry-l6-ci-history"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=45) as response:
        return response.read()


def collect(out):
    rawdir, logdir = out / "raw", out / "raw" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    cutoff = dt.datetime.now(dt.timezone.utc).isoformat()
    runs, page = {}, 1
    while len(runs) < 100:
        url = API + f"/actions/runs?per_page=100&page={page}"
        raw = get_bytes(url)
        (rawdir / f"runs-page-{page:03}.json").write_bytes(raw)
        batch = json.loads(raw)["workflow_runs"]
        if not batch:
            break
        for run in batch:
            if run["name"] == WORKFLOW and timestamp(run["created_at"]) <= timestamp(cutoff):
                runs[run["id"]] = run
        page += 1
    selected = sorted(runs.values(), key=lambda r: (r["created_at"], r["id"]), reverse=True)[:100]
    if len(selected) != 100:
        raise ValueError("L6_EXACT_100_RUNS: found " + str(len(selected)))
    jobs = []
    for run in selected:
        for attempt in range(1, run["run_attempt"] + 1):
            page = 1
            while True:
                url = API + f"/actions/runs/{run['id']}/attempts/{attempt}/jobs?per_page=100&page={page}"
                raw = get_bytes(url)
                (rawdir / f"jobs-{run['id']}-{attempt}-{page}.json").write_bytes(raw)
                batch = json.loads(raw)["jobs"]
                jobs.extend({**j, "_requested_run": run["id"], "_requested_attempt": attempt} for j in batch)
                if len(batch) < 100:
                    break
                page += 1
    snapshot = {"collected_at": cutoff, "repo": REPO, "runs": selected, "jobs": jobs}
    (out / "snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False) + "\n", encoding="utf-8")
    errors = {}
    def one(job):
        try:
            raw = get_bytes(API + f"/actions/jobs/{job['id']}/logs")
            (logdir / f"{job['id']}.log.gz").write_bytes(gzip.compress(raw, mtime=0))
        except Exception as exc:
            return str(job["id"]), type(exc).__name__ + ": " + str(exc)
    failures = [j for j in jobs if j.get("conclusion") in ("failure", "timed_out")]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for error in pool.map(one, failures):
            if error:
                errors[error[0]] = error[1]
    (out / "log-errors.json").write_text(json.dumps(errors, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("collect", "summarize"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "collect":
        collect(args.out)
    snapshot = json.loads((args.out / "snapshot.json").read_text(encoding="utf-8"))
    logs = {}
    for path in sorted((args.out / "raw" / "logs").glob("*.log*")):
        raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
        logs[path.name.split(".", 1)[0]] = raw.decode("utf-8", errors="replace")
    result = summarize(snapshot, logs)
    (args.out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("scope", "failure_categories", "retry_transitions")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
