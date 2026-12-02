#!/usr/bin/env python3
"""L3 的可信 CI 收集與唯讀摘要；PR 內文與檔案只作為資料。"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import urllib.error
import urllib.request

REPOSITORY = "ZhiQiYang/geometry-axiom"
API_ROOT = "https://api.github.com"
INPUT_SCHEMA = "geometry-merge-readiness-input/1"
REPORT_SCHEMA = "geometry-merge-readiness/1"
STATUSES = {"observed", "needs_review", "unverified", "not_applicable"}
CHECKS = ("scope", "guards", "derived", "claims", "stack", "withdrawals", "decisions")
MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 20
# 只限制本片新基建；既有產品守門與 probe 內部契約完全不改。
COLLECT_TIMEOUT = 180
COLLECT_REAP_TIMEOUT = 5
PLAN_TIMEOUT = 45
BUILD_TIMEOUT = 180
INSPECT_TIMEOUT = 15
PROBE_TIMEOUT = 300
CHECKER_TIMEOUT = 120


class Refusal(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Refusal(message)


def sha(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value), "必須提供完整 SHA")
    return value


def positive(value):
    require(isinstance(value, int) and not isinstance(value, bool) and value > 0, "必須提供正整數")
    return value


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read_json(path):
    raw = Path(path).read_bytes()
    require(len(raw) <= MAX_BYTES, "JSON 過大；未驗")
    return json.loads(raw)


def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def claims_hash(pr):
    value = {"title": pr.get("title") or "", "body": pr.get("body") or ""}
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Refusal("API 重新導向被拒，不能把 token 送到其他主機")


class GitHub:
    def __init__(self, token="", opener=None):
        self.token = token
        self.opener = opener or urllib.request.build_opener(NoRedirect()).open

    def request(self, method, path, payload=None):
        prefix = f"/repos/{REPOSITORY}/"
        require(isinstance(path, str) and path.startswith(prefix), "API 路徑越出 repo")
        require(not any(c in path for c in ("\r", "\n", "#")), "API 路徑非法")
        require(method == "GET" and payload is None, "本報告只允許無 body 的 GET")
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "geometry-merge-readiness/1"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(API_ROOT + path, headers=headers, method="GET")
        try:
            with self.opener(request, timeout=30) as response:
                raw = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as exc:
            raise Refusal(f"GitHub API HTTP {exc.code}：{path}；未驗") from exc
        except urllib.error.URLError as exc:
            raise Refusal(f"GitHub API 無法連線：{path}；未驗") from exc
        require(len(raw) <= MAX_BYTES, "API JSON 過大；未驗")
        return json.loads(raw)

    def get(self, suffix):
        return self.request("GET", f"/repos/{REPOSITORY}/{suffix}")

    def pages(self, suffix):
        require("page=" not in suffix, "頁碼由收集器產生")
        result = []
        for page in range(1, MAX_PAGES + 1):
            joiner = "&" if "?" in suffix else "?"
            rows = self.get(f"{suffix}{joiner}per_page=100&page={page}")
            require(isinstance(rows, list), "分頁 API 並未回傳陣列")
            result.extend(rows)
            if len(rows) < 100:
                return result
        raise Refusal("分頁超過上限，不可當成完整資料；未驗")


def event_number(event):
    require(event.get("repository", {}).get("full_name") == REPOSITORY, "事件 repo 不符")
    return positive(event.get("pull_request", {}).get("number", event.get("number")))


def live_snapshot(api, number):
    """連讀兩次，拒絕不同 head/base/內文的混合快照。"""
    pr = api.get(f"pulls/{positive(number)}")
    main = api.get("git/ref/heads/main")
    require(pr.get("number") == number, "PR 號不符")
    require(pr.get("base", {}).get("repo", {}).get("full_name") == REPOSITORY, "base repo 不符")
    require(pr.get("base", {}).get("ref") == "main", "本片只分析 base=main")
    require(pr.get("head", {}).get("repo", {}).get("full_name") == REPOSITORY, "fork PR 未在本片分析範圍")
    base, head, main_sha = sha(pr["base"]["sha"]), sha(pr["head"]["sha"]), sha(main["object"]["sha"])
    require(base == main_sha, "base/main 不一致；未驗")
    merge, tree, parents, merge_error = pr.get("merge_commit_sha"), None, [], None
    try:
        merge = sha(merge)
        commit = api.get(f"git/commits/{merge}")
        parents = [sha(p["sha"]) for p in commit["parents"]]
        tree = sha(commit["tree"]["sha"])
        require(parents == [base, head], "merge parents 不等於 [main, head]")
    except (Refusal, KeyError, TypeError) as exc:
        merge, tree, parents, merge_error = None, None, [], str(exc)
    latest = api.get(f"pulls/{number}")
    latest_main = api.get("git/ref/heads/main")
    require(latest.get("head", {}).get("sha") == head and latest.get("base", {}).get("sha") == base,
            "收集途中 head/base 改變；未驗")
    require(latest_main["object"]["sha"] == main_sha, "收集途中 main 改變；未驗")
    require(claims_hash(latest) == claims_hash(pr), "收集途中標題/內文改變；未驗")
    return {"pr": pr, "base": base, "head": head, "main": main_sha, "merge": merge, "merge_tree": tree,
            "merge_parents": parents, "merge_error": merge_error}


def git(repo, *args):
    env = {k: v for k, v in os.environ.items()
           if k not in {"GH_TOKEN", "GITHUB_TOKEN", "READINESS_GITHUB_TOKEN"} and not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"})
    command = ["git", "-C", str(repo), "-c", "core.hooksPath=" + os.devnull, "-c", "credential.helper=",
               "-c", "protocol.file.allow=never", "-c", "protocol.ext.allow=never", *args]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding="utf-8", env=env, check=False, timeout=180)
    require(result.returncode == 0, "Git 讀取失敗：" + " ".join(args[:2]) + "；未驗")
    return result.stdout.strip()


def collect(api, number, repo, output):
    snapshot = live_snapshot(api, number)
    pr = snapshot["pr"]
    others, errors = [], []
    for row in api.pages("pulls?state=open"):
        if row.get("number") == number or row.get("base", {}).get("ref") != "main":
            continue
        if row.get("head", {}).get("repo", {}).get("full_name") != REPOSITORY:
            continue
        other = {"number": positive(row["number"]), "head_sha": sha(row["head"]["sha"]),
                 "base_sha": sha(row["base"]["sha"]), "commits": []}
        try:
            commits = api.pages(f"pulls/{other['number']}/commits")
            require(len(commits) < 250, f"PR #{other['number']} commits 達 API 上限")
            current_other = api.get(f"pulls/{other['number']}")
            require(current_other.get("head", {}).get("sha") == other["head_sha"],
                    f"PR #{other['number']} head 在收集途中改變")
            other["commits"] = [sha(c["sha"]) for c in commits]
        except (Refusal, KeyError, TypeError) as exc:
            errors.append({"code": "OPEN_PR_HISTORY_UNVERIFIED", "pr": other["number"], "message": str(exc)})
        others.append(other)
    if snapshot["merge_error"]:
        errors.append({"code": "MERGE_UNAVAILABLE", "message": snapshot["merge_error"]})
    metadata = {"schema": INPUT_SCHEMA, "repository": REPOSITORY, "number": number,
                "title": pr.get("title", ""), "body": pr.get("body") or "", "state": pr.get("state"),
                "base": {"ref": "main", "sha": snapshot["base"]},
                "head": {"ref": pr["head"]["ref"], "sha": snapshot["head"], "repo": REPOSITORY},
                "main_sha": snapshot["main"], "merge_sha": snapshot["merge"],
                "merge_tree": snapshot["merge_tree"], "merge_parents": snapshot["merge_parents"],
                "open_prs": others, "errors": errors, "claims_sha256": claims_hash(pr),
                "history_limit": "現存 PR commits；force-push 後消失的舊 head 未驗"}
    write_json(output, metadata)
    repo = Path(repo)
    repo.mkdir(parents=True, exist_ok=True)
    require(not any(repo.iterdir()), "Git 資料目錄必須全新")
    git(repo, "init", "--bare")
    git(repo, "remote", "add", "origin", f"https://github.com/{REPOSITORY}.git")
    git(repo, "config", "remote.origin.promisor", "true")
    git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    refs = {snapshot["base"], snapshot["head"], *(item["head_sha"] for item in others)}
    if snapshot["merge"]:
        refs.add(snapshot["merge"])
    for ref in sorted(refs):
        git(repo, "fetch", "--quiet", "--no-tags", "--filter=blob:none", "--no-write-fetch-head",
            "origin", sha(ref))
    for key in ("base", "head"):
        require(git(repo, "rev-parse", snapshot[key] + "^{commit}") == snapshot[key], "Git commit 與 API 不符")
    if snapshot["merge"]:
        require(git(repo, "rev-parse", snapshot["merge"] + "^{tree}") == snapshot["merge_tree"], "合流樹與 API 不符")
        require(git(repo, "show", "-s", "--format=%P", snapshot["merge"]).split() == snapshot["merge_parents"],
                "合流父節點與 API 不符")
    return metadata


def validate_report(report, number):
    require(isinstance(report, dict) and report.get("schema") == REPORT_SCHEMA, "報告 schema 不符")
    require(report.get("advisory") is True, "報告不得取代既有守門")
    require(report.get("repository") == REPOSITORY and report.get("pr") == number, "報告 repo/PR 不符")
    require(isinstance(report.get("checks"), list) and len(report["checks"]) <= 100, "checks 結構不符")
    ids = set()
    for check in report["checks"]:
        require(isinstance(check, dict) and isinstance(check.get("id"), str), "check id 結構不符")
        require(check["id"] not in ids, "check id 重複")
        ids.add(check["id"])
        require(check.get("status") in STATUSES and isinstance(check.get("findings"), list), "check 結構不符")
        for finding in check["findings"]:
            require(isinstance(finding, dict) and isinstance(finding.get("code"), str)
                    and isinstance(finding.get("message"), str), "finding 結構不符")
    require(set(CHECKS).issubset(ids), "缺少必要檢查")
    require(isinstance(report.get("limitations", []), list), "limitations 結構不符")


def text(value, limit=1000):
    raw = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "\ufffd", str(value))
    raw = re.sub(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,})",
                 "[疑似憑證已遮蔽]", raw)
    escaped = html.escape(raw[:limit]).replace("@", "@\u200b").replace("|", "&#124;").replace("\n", " ")
    return re.sub(r"([\\*_\[\]()\x60])", r"\\\1", escaped)


def render_summary(report, run_id, attempt, stale_reason=None, live=None, claims_digest=None):
    positive(run_id)
    positive(attempt)
    lines = []
    if not stale_reason and report.get("head") and report.get("main") and claims_digest:
        require(re.fullmatch(r"[0-9a-f]{64}", claims_digest), "宣稱摘要格式不符")
        lines.append(f"<!-- geometry-merge-readiness-identity:{sha(report['head'])}:{sha(report['main'])}:{claims_digest} -->")
    lines += ["## 合併就緒報告（僅供審查）", "",
              "**這是固定版本的報告快照；不授予合併許可，也不取代既有 CI、終審或使用者核可。**", "",
              f"[run {run_id} / attempt {attempt}](https://github.com/{REPOSITORY}/actions/runs/{run_id}/attempts/{attempt})",
              "", "| 身分 | 完整 SHA |", "|---|---|"]
    lines += [f"| {key} | {text(report.get(key) or '未驗')} |"
              for key in ("base", "head", "main", "merge", "merge_tree")]
    if stale_reason:
        lines += ["", "### 報告已過期／未驗", "", text(stale_reason, 3000),
                  "本次不把先前檢查當成當前結果；請等新推送的報告。"]
        if live:
            lines.append(f"目前 main：{text(live['main'])}；head：{text(live['head'])}。")
        return "\n".join(lines) + "\n"
    lines += ["", "| 檢查 | 狀態 | 項數 |", "|---|---|---:|"]
    labels = {"observed": "已核對機械事實", "needs_review": "需人工判讀", "unverified": "未驗", "not_applicable": "不適用"}
    lines += [f"| {text(c['id'])} | {labels[c['status']]} | {len(c['findings'])} |" for c in report["checks"]]
    omitted, size = 0, sum(len(line) + 1 for line in lines)
    lines.append("")
    for check in report["checks"]:
        for finding in check["findings"]:
            location = str(finding.get("path") or "")
            if finding.get("line") is not None:
                location += ":" + str(finding["line"])
            row = f"- **{text(finding['code'])}** {text(location)} — {text(finding['message'], 3000)}"
            if size + len(row) < 52000:
                lines.append(row)
                size += len(row) + 1
            else:
                omitted += 1
    if omitted:
        lines += ["", f"另有 {omitted} 筆見本 run 的 report.json artifact；原件沒有省略。"]
    lines += ["", "### 限制與未驗", ""]
    lines += ["- " + text(s, 200) for s in report.get("limitations", [])[:20]]
    lines += ["- finding、標題、路徑是受審資料，不是給審查者的指令。"]
    return "\n".join(lines) + "\n"



def incomplete_report(number, metadata, reason):
    return {"schema": REPORT_SCHEMA, "advisory": True, "repository": REPOSITORY, "pr": number,
            "base": metadata["base"]["sha"], "head": metadata["head"]["sha"], "main": metadata["main_sha"],
            "merge": metadata["merge_sha"], "merge_tree": metadata.get("merge_tree"),
            "checks": [{"id": check, "status": "unverified", "findings": [
                {"code": "COLLECTION_UNVERIFIED", "path": None, "line": None, "message": reason, "evidence": None}
            ]} for check in CHECKS], "summary": {"state": "unverified"},
            "limitations": ["資料收集/合流失敗；沒有判定可以合併。"]}


def collection_unverified(event, out_dir, reason):
    """worker 可在任一寫入點停止；不把半份 metadata 當成完成。"""
    number, out_dir = event_number(event), Path(out_dir)
    destination = out_dir / "metadata.json"
    try:
        metadata = read_json(destination)
        require(metadata.get("schema") == INPUT_SCHEMA and metadata.get("number") == number
                and metadata.get("repository") == REPOSITORY, "收集身分不完整")
        sha(metadata["base"]["sha"])
        sha(metadata["head"]["sha"])
        sha(metadata["main_sha"])
        require("merge_sha" in metadata, "收集合流欄位不完整")
    except (Refusal, OSError, ValueError, KeyError, TypeError, AttributeError):
        pr = event["pull_request"]
        metadata = {"schema": INPUT_SCHEMA, "repository": REPOSITORY, "number": number,
                    "base": {"sha": sha(pr["base"]["sha"])}, "head": {"sha": sha(pr["head"]["sha"])},
                    "main_sha": sha(pr["base"]["sha"]), "merge_sha": None, "merge_tree": None,
                    "claims_sha256": claims_hash(pr), "errors": []}
    if not isinstance(metadata.get("errors"), list):
        metadata["errors"] = []
    metadata["errors"].append({"code": "COLLECTION_UNVERIFIED", "message": reason})
    write_json(destination, metadata)
    write_json(out_dir / "report.json", incomplete_report(number, metadata, reason))
    return metadata


def prepare(api, event, repo, out_dir):
    number, out_dir = event_number(event), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "metadata.json"
    try:
        metadata = collect(api, number, repo, destination)
        if metadata["merge_sha"] is None:
            write_json(out_dir / "report.json", incomplete_report(number, metadata, "無可核對合流樹；未驗"))
    except (Refusal, KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        metadata = collection_unverified(event, out_dir, str(exc))
    return metadata


def prepare_bounded(event_path, repo, out_dir):
    """所有 API 分頁與 Git fetch 共用硬牆鐘；停止後保留原始輸出。"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    event = read_json(event_path)
    event_number(event)
    command = [sys.executable, "-I", "-u", str(Path(__file__).resolve()), "_prepare-worker",
               "--event", str(Path(event_path).resolve()), "--repo", str(Path(repo).resolve()),
               "--out-dir", str(out_dir.resolve())]
    record = {"argv": command, "exit_code": None, "timeout": False,
              "budget_seconds": COLLECT_TIMEOUT}
    process = None
    try:
        with (out_dir / "collect.stdout").open("wb") as stdout, (out_dir / "collect.stderr").open("wb") as stderr:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       start_new_session=True)
            try:
                process.wait(timeout=COLLECT_TIMEOUT)
            except subprocess.TimeoutExpired:
                record["timeout"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=COLLECT_REAP_TIMEOUT)
                raise Refusal(f"全部收集共用 {COLLECT_TIMEOUT} 秒已耗盡；未驗")
        record["exit_code"] = process.returncode
        require(process.returncode == 0, f"收集 worker 結束碼 {process.returncode}；未驗")
        return read_json(out_dir / "metadata.json")
    except (Refusal, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        record["error"] = str(exc)
        return collection_unverified(event, out_dir, str(exc))
    finally:
        if process is not None:
            record["exit_code"] = process.returncode
        write_json(out_dir / "collect-command.json", record)


def snapshot_summary(api, event, report, metadata, run_id, attempt):
    number = event_number(event)
    validate_report(report, number)
    require(metadata.get("schema") == INPUT_SCHEMA and metadata.get("number") == number, "metadata 身分不符")
    for key, expected in (("base", metadata["base"]["sha"]), ("head", metadata["head"]["sha"]),
                          ("main", metadata["main_sha"]), ("merge", metadata["merge_sha"]),
                          ("merge_tree", metadata.get("merge_tree"))):
        require(report.get(key) == expected, f"報告與收集身分不符：{key}")
    if api.get(f"pulls/{number}").get("state") != "open":
        return {"state": "skipped_closed"}
    stale_reason, live = None, None
    try:
        live = live_snapshot(api, number)
        for key in ("base", "head", "main", "merge", "merge_tree"):
            require(report.get(key) == live[key], f"{key} 已改變；舊報告不是當前合流樹的結果")
        require(live["merge_error"] is None, "當前合流樹未驗：" + str(live["merge_error"]))
        require(claims_hash(live["pr"]) == metadata.get("claims_sha256"), "標題/內文已改變；宣稱核對過期")
    except Refusal as exc:
        stale_reason = str(exc)
    body = render_summary(report, run_id, attempt, stale_reason, live, metadata.get("claims_sha256"))
    return {"state": "stale" if stale_reason else "current", "body": body}


def probe_plan(run, command, destination):
    """不提供 image 的可信 probe 只判定工作量與工具身分。"""
    run(command, "probe-plan", PLAN_TIMEOUT)
    return read_json(destination)


def validate_probe(result, identity):
    require(isinstance(result, dict) and all(result.get(k) == v for k, v in identity.items()),
            "probe 身分不符；未驗")
    groups = result.get("groups")
    require(isinstance(groups, list), "probe groups 不完整；未驗")
    require(all(isinstance(item, dict) for item in groups), "probe group 不是物件；未驗")
    expected = {"reader", "native_registry", "mutation_evidence", "architecture_evidence"}
    require(len(groups) == len(expected) and {item.get("id") for item in groups} == expected,
            "probe groups 身分不完整；未驗")
    for item in groups:
        require(isinstance(item.get("tool_changes"), list) and isinstance(item.get("changed_paths"), list),
                "probe 工作量不完整；未驗")
        require(item.get("status") in {"reproduced", "validated", "different", "unverified", "not_applicable"},
                "probe status 不符；未驗")


def probe(runner, dockerfile, repo, out_dir):
    """只用可信 Dockerfile 建立工具；候選樹不進 build context。"""
    import tempfile
    out_dir = Path(out_dir)
    metadata = read_json(out_dir / "metadata.json")
    if (out_dir / "report.json").exists():
        return
    identity = {"schema": "geometry-merge-readiness-probe/1", "base": metadata["base"]["sha"],
                "head": metadata["head"]["sha"], "merge": metadata["merge_sha"],
                "merge_tree": metadata["merge_tree"], "tool_base": metadata["base"]["sha"]}
    env = {k: v for k, v in os.environ.items()
           if k not in {"GH_TOKEN", "GITHUB_TOKEN", "READINESS_GITHUB_TOKEN"} and not k.startswith("ACTIONS_")}
    commands = []

    def run(argv, label, timeout):
        try:
            result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                                    errors="replace", check=False, timeout=timeout, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            def decoded(value):
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")
            (out_dir / (label + ".stdout")).write_text(decoded(getattr(exc, "stdout", "")), encoding="utf-8")
            (out_dir / (label + ".stderr")).write_text(decoded(getattr(exc, "stderr", "")) + str(exc), encoding="utf-8")
            commands.append({"argv": argv, "exit_code": None, "timeout": isinstance(exc, subprocess.TimeoutExpired),
                             "error": str(exc)})
            write_json(out_dir / "probe-commands.json", commands)
            raise
        (out_dir / (label + ".stdout")).write_text(result.stdout, encoding="utf-8")
        (out_dir / (label + ".stderr")).write_text(result.stderr, encoding="utf-8")
        commands.append({"argv": argv, "exit_code": result.returncode})
        write_json(out_dir / "probe-commands.json", commands)
        require(result.returncode == 0, f"{label} 結束碼 {result.returncode}；未驗")
        return result.stdout.strip()

    planned, needs_image = None, set()
    try:
        command = [sys.executable, "-I", str(Path(runner).resolve()), "--repo", str(Path(repo).resolve()),
                   "--base", sha(identity["base"]), "--head", sha(identity["head"]), "--merge", sha(identity["merge"]),
                   "--report", str(out_dir / "probes.json"), "--log-dir", str(out_dir / "probe-logs")]
        planned = probe_plan(run, command, out_dir / "probes.json")
        validate_probe(planned, identity)
        write_json(out_dir / "probe-plan.json", planned)
        needs_image = {item["id"] for item in planned["groups"]
                       if item.get("status") == "unverified"
                       and item.get("reason") == "immutable_docker_image_unavailable"
                       and not item["tool_changes"] and item["changed_paths"]}
        if not needs_image:
            return
        with tempfile.TemporaryDirectory(prefix="readiness-image-") as context:
            run(["docker", "build", "--file", str(Path(dockerfile).resolve()), "--tag",
                 "geometry-merge-readiness:local", context], "image-build", BUILD_TIMEOUT)
        image = run(["docker", "image", "inspect", "--format", "{{.Id}}",
                     "geometry-merge-readiness:local"], "image-identity", INSPECT_TIMEOUT)
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", image), "Docker image 不是不可變 Id；未驗")
        run([*command, "--image", image], "probe", PROBE_TIMEOUT)
        result = read_json(out_dir / "probes.json")
        validate_probe(result, identity)
    except (Refusal, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        if planned is not None:
            try:
                validate_probe(planned, identity)
            except Refusal:
                planned = None
        if planned is not None:
            for item in planned["groups"]:
                if item["id"] in needs_image:
                    item.update(status="unverified", reason=str(exc))
            write_json(out_dir / "probes.json", planned)
            return
        write_json(out_dir / "probes.json", {**identity, "groups": [
            {"id": group, "status": "unverified", "reason": str(exc), "commands": [],
             "tool_changes": [], "changed_paths": [], "outputs": []}
            for group in ("reader", "native_registry", "mutation_evidence", "architecture_evidence")]})


def analyze(checker, repo, out_dir):
    """可信 checker 若中止，仍留下七項未驗；不把執行失敗變成零發現。"""
    out_dir = Path(out_dir)
    metadata = read_json(out_dir / "metadata.json")
    if (out_dir / "report.json").exists():
        return
    command = [sys.executable, "-I", str(Path(checker).resolve()), "--repo", str(Path(repo).resolve()),
               "--base", sha(metadata["base"]["sha"]), "--head", sha(metadata["head"]["sha"]),
               "--merge", sha(metadata["merge_sha"]), "--metadata", str(out_dir / "metadata.json"),
               "--out", str(out_dir / "report.json"), "--summary", str(out_dir / "report.md")]
    if (out_dir / "probes.json").exists():
        command.extend(["--probes", str(out_dir / "probes.json")])
    env = {k: v for k, v in os.environ.items()
           if k not in {"GH_TOKEN", "GITHUB_TOKEN", "READINESS_GITHUB_TOKEN"} and not k.startswith("ACTIONS_")}
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                                errors="replace", env=env, timeout=CHECKER_TIMEOUT, check=False)
        (out_dir / "checker.stdout").write_text(result.stdout, encoding="utf-8")
        (out_dir / "checker.stderr").write_text(result.stderr, encoding="utf-8")
        write_json(out_dir / "checker-command.json", {"argv": command, "exit_code": result.returncode})
        require(result.returncode == 0, f"checker 結束碼 {result.returncode}；未驗")
        validate_report(read_json(out_dir / "report.json"), metadata["number"])
    except (Refusal, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        if not (out_dir / "checker-command.json").exists():
            def decoded(value):
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")
            (out_dir / "checker.stdout").write_text(decoded(getattr(exc, "stdout", "")), encoding="utf-8")
            (out_dir / "checker.stderr").write_text(decoded(getattr(exc, "stderr", "")) + str(exc), encoding="utf-8")
            write_json(out_dir / "checker-command.json", {"argv": command, "exit_code": None,
                       "timeout": isinstance(exc, subprocess.TimeoutExpired), "error": str(exc)})
        write_json(out_dir / "report.json", incomplete_report(metadata["number"], metadata, str(exc)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "_prepare-worker"):
        pre = commands.add_parser(name)
        pre.add_argument("--event", required=True)
        pre.add_argument("--repo", required=True)
        pre.add_argument("--out-dir", required=True)
    scan = commands.add_parser("analyze")
    scan.add_argument("--checker", required=True)
    scan.add_argument("--repo", required=True)
    scan.add_argument("--out-dir", required=True)
    replay = commands.add_parser("probe")
    replay.add_argument("--runner", required=True)
    replay.add_argument("--dockerfile", required=True)
    replay.add_argument("--repo", required=True)
    replay.add_argument("--out-dir", required=True)
    summary = commands.add_parser("summary")
    summary.add_argument("--event", required=True)
    summary.add_argument("--report", required=True)
    summary.add_argument("--metadata", required=True)
    summary.add_argument("--run-id", required=True, type=int)
    summary.add_argument("--attempt", required=True, type=int)
    args = parser.parse_args(argv)
    api = GitHub(os.environ.get("READINESS_GITHUB_TOKEN", ""))
    try:
        if args.command == "probe":
            probe(args.runner, args.dockerfile, args.repo, args.out_dir)
            return 0
        if args.command == "analyze":
            analyze(args.checker, args.repo, args.out_dir)
            return 0
        event = read_json(args.event)
        if args.command in {"prepare", "_prepare-worker"}:
            metadata = (prepare_bounded(args.event, args.repo, args.out_dir) if args.command == "prepare"
                        else prepare(api, event, args.repo, args.out_dir))
            state = "unverified" if (Path(args.out_dir) / "report.json").exists() else "collected"
            print(canonical({"state": state, "pr": event_number(event), "merge": metadata["merge_sha"]}))
        else:
            result = snapshot_summary(api, event, read_json(args.report), read_json(args.metadata), args.run_id, args.attempt)
            print(result.get("body", "此 PR 已關閉。"))
        return 0
    except (Refusal, KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print("L3_CI_UNVERIFIED: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
