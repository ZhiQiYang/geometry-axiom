#!/usr/bin/env python3
"""Resolve an authorized L2 dispatch to the actual PR test-merge commit.

This read-only main-branch helper never changes GITHUB_SHA or a receipt's head.
GitHub still attaches a main dispatch's check suite to main; this is an actual
rerun of the existing jobs, not a replacement for the PR's required checks.
"""
import hashlib
import base64
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPO = "ZhiQiYang/geometry-axiom"
OWNER = ("ZhiQiYang", 59477728, "User")
BOT = ("github-actions[bot]", 41898282, "Bot")
PARENT_WORKFLOW = ".github/workflows/evidence-adopt.yml"
PUBLISH_JOB = "Publish adopted evidence"
LIMIT = 1024 * 1024


class Refusal(ValueError):
    pass


def require(condition, marker):
    if not condition:
        raise Refusal(marker)


def sha(value, marker):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value), marker)
    return value


def number(value, marker):
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,19}", value), marker)
    return int(value)


def identity(value, expected):
    return isinstance(value, dict) and (value.get("login"), value.get("id"), value.get("type")) == expected


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "P536L2_CI_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def pages(api, path, key):
    result = []
    for page in range(1, 101):
        response = api(f"{path}?per_page=100&page={page}")
        require(isinstance(response, dict) and isinstance(response.get(key), list), "P536L2_CI_API_SHAPE")
        result.extend(response[key])
        if len(result) == response.get("total_count"):
            return result
        require(len(response[key]) == 100 and len(result) < response.get("total_count", -1), "P536L2_CI_API_PAGINATION")
    raise Refusal("P536L2_CI_API_PAGINATION")


def publication(env, inputs, pr, repo, api, download):
    run_id = number(inputs.get("parent_run_id", ""), "P536L2_CI_PARENT_RUN_REQUIRED")
    attempt = number(inputs.get("parent_run_attempt", ""), "P536L2_CI_PARENT_ATTEMPT")
    require(str(run_id) != env["GITHUB_RUN_ID"], "P536L2_CI_PARENT_RUN_REQUIRED")
    parent = api(f"/actions/runs/{run_id}")
    require(parent.get("id") == run_id and parent.get("run_attempt") == attempt, "P536L2_CI_PARENT_ATTEMPT")
    require(identity(parent.get("actor"), OWNER) and identity(parent.get("triggering_actor"), OWNER), "P536L2_CI_PARENT_OWNER")
    require(parent.get("path") == PARENT_WORKFLOW and parent.get("head_branch") == "main"
            and parent.get("event") in ("workflow_dispatch", "issue_comment"), "P536L2_CI_PARENT_WORKFLOW")
    parent_sha = sha(parent.get("head_sha"), "P536L2_CI_PARENT_WORKFLOW")
    for key in ("repository", "head_repository"):
        require((parent.get(key) or {}).get("id") == repo["id"]
                and (parent.get(key) or {}).get("full_name") == REPO, "P536L2_CI_PARENT_REPOSITORY")
    require((parent.get("status"), parent.get("conclusion")) in (("in_progress", None), ("completed", "success")),
            "P536L2_CI_PARENT_STATE")
    jobs = pages(api, f"/actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs")
    publisher = [job for job in jobs if job.get("name") == PUBLISH_JOB]
    require(len(publisher) == 1 and publisher[0].get("run_id") == run_id
            and publisher[0].get("status") == "completed" and publisher[0].get("conclusion") == "success",
            "P536L2_CI_PUBLISH_JOB_SUCCEEDED")
    artifacts = pages(api, f"/actions/runs/{run_id}/artifacts", "artifacts")
    selected = [item for item in artifacts if item.get("name") == f"l2-published-{run_id}-{attempt}"]
    require(len(selected) == 1 and selected[0].get("expired") is False, "P536L2_CI_ARTIFACT_REQUIRED")
    artifact = selected[0]
    origin = artifact.get("workflow_run") or {}
    require(origin.get("id") == run_id and origin.get("head_sha") == parent_sha
            and origin.get("head_branch") == "main" and origin.get("repository_id") == repo["id"]
            and origin.get("head_repository_id") == repo["id"], "P536L2_CI_ARTIFACT_PROVENANCE")
    raw = download(artifact)
    require(isinstance(raw, bytes) and len(raw) <= LIMIT, "P536L2_CI_ARTIFACT_SIZE")
    require(artifact.get("digest") == "sha256:" + hashlib.sha256(raw).hexdigest(), "P536L2_CI_ARTIFACT_DIGEST")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            require(len(members) == 1 and members[0].filename == "published.json"
                    and members[0].file_size <= LIMIT
                    and stat.S_IFMT(members[0].external_attr >> 16) in (0, stat.S_IFREG), "P536L2_CI_ARTIFACT_MEMBERS")
            receipt = unique_json(archive.read(members[0]))
    except (zipfile.BadZipFile, UnicodeError, json.JSONDecodeError) as error:
        raise Refusal("P536L2_CI_ARTIFACT_JSON") from error
    required = {"schema", "pr_number", "source_head", "adopted_head", "branch", "base_sha", "run_id", "run_attempt"}
    require(isinstance(receipt, dict) and set(receipt) == required
            and receipt["schema"] == "geometry-evidence-publication/1"
            and receipt["pr_number"] == pr["number"] and receipt["run_id"] == run_id
            and receipt["run_attempt"] == attempt and receipt["adopted_head"] == pr["head"]["sha"]
            and receipt["branch"] == pr["head"]["ref"] and receipt["base_sha"] == pr["base"]["sha"],
            "P536L2_CI_PUBLICATION_BINDING")
    source = sha(receipt["source_head"], "P536L2_CI_PUBLICATION_PARENT")
    commit = api("/git/commits/" + receipt["adopted_head"])
    require(commit.get("sha") == receipt["adopted_head"]
            and [item.get("sha") for item in commit.get("parents", [])] == [source], "P536L2_CI_PUBLICATION_PARENT")


def resolve(env, event, api, download):
    event_name = env.get("GITHUB_EVENT_NAME")
    if event_name in ("pull_request", "push"):
        pr = event.get("pull_request") or {}
        return {"execution_sha": sha(env.get("GITHUB_SHA"), "P536L2_CI_EVENT_SHA"),
                "pr_head": (pr.get("head") or {}).get("sha", ""),
                "base_sha": (pr.get("base") or {}).get("sha", event.get("before", "")), "event_name": event_name}
    require(event_name == "workflow_dispatch" and env.get("GITHUB_REPOSITORY") == REPO
            and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_WORKFLOW_REF") == REPO + "/.github/workflows/integration-tests.yml@refs/heads/main",
            "P536L2_CI_TRUSTED_WORKFLOW")
    actor, triggering = env.get("GITHUB_ACTOR"), env.get("GITHUB_TRIGGERING_ACTOR")
    owner = actor == OWNER[0] and triggering == OWNER[0]
    bot = actor == BOT[0] and triggering in (BOT[0], OWNER[0])
    require(owner or bot, "P536L2_CI_OWNER_OR_PROVEN_BOT")
    own_run_id = number(env.get("GITHUB_RUN_ID", ""), "P536L2_CI_OWN_RUN")
    own_attempt = number(env.get("GITHUB_RUN_ATTEMPT", ""), "P536L2_CI_OWN_RUN")
    own_run = api(f"/actions/runs/{own_run_id}")
    require(own_run.get("id") == own_run_id and own_run.get("run_attempt") == own_attempt
            and identity(own_run.get("actor"), OWNER if owner else BOT)
            and identity(own_run.get("triggering_actor"), OWNER if triggering == OWNER[0] else BOT)
            and identity(event.get("sender"), OWNER if owner else BOT), "P536L2_CI_OWNER_OR_PROVEN_BOT")
    inputs = event.get("inputs") or {}
    pr_number = number(inputs.get("pr_number", ""), "P536L2_CI_PR_NUMBER")
    expected_head = sha(inputs.get("expected_head"), "P536L2_CI_CURRENT_HEAD")
    repo = api("")
    require(repo.get("full_name") == REPO and repo.get("fork") is False
            and type(repo.get("id")) is int, "P536L2_CI_SAME_REPOSITORY")
    pr = api(f"/pulls/{pr_number}")
    require(pr.get("number") == pr_number and pr.get("state") == "open" and pr.get("merged") is False, "P536L2_CI_OPEN_PR")
    for key in ("head", "base"):
        source_repo = (pr.get(key) or {}).get("repo") or {}
        require(source_repo.get("id") == repo["id"] and source_repo.get("full_name") == REPO
                and source_repo.get("fork") is False, "P536L2_CI_SAME_REPOSITORY")
    require(pr["base"].get("ref") == "main" and pr["head"].get("ref") not in (None, "", "main"), "P536L2_CI_BRANCH")
    require(pr["head"].get("sha") == expected_head, "P536L2_CI_CURRENT_HEAD")
    base_sha = sha(pr["base"].get("sha"), "P536L2_CI_BASE_SHA")
    merge_sha = sha(pr.get("merge_commit_sha"), "P536L2_CI_MERGE_SHA")
    merge = api("/git/commits/" + merge_sha)
    require(merge.get("sha") == merge_sha
            and [p.get("sha") for p in merge.get("parents", [])] == [base_sha, expected_head], "P536L2_CI_REAL_MERGE_PARENTS")
    if bot:
        publication(env, inputs, pr, repo, api, download)
    return {"execution_sha": merge_sha, "pr_head": expected_head, "base_sha": base_sha, "event_name": "workflow_dispatch"}


def registry_base(env, event, api, download, actual_head, actual_parents):
    require(env.get("GITHUB_EVENT_NAME") == "workflow_dispatch", "P536L2_CI_REGISTRY_DISPATCH_ONLY")
    context = resolve(env, event, api, download)
    require(actual_head == context["execution_sha"] and actual_parents == [context["base_sha"], context["pr_head"]],
            "P536L2_CI_REGISTRY_ACTUAL_MERGE")
    return {"sha": context["base_sha"], "source": "verified-owner-dispatch-test-merge-first-parent"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class GitHub:
    def __init__(self, token):
        self.snapshot = None
        if os.environ.get("L2_ISOLATED") == "1":
            require(not token, "L2H_NO_ISOLATED_CREDENTIAL")
            state = Path(os.environ.get("L2_STATE_DIR", ""))
            snapshot = Path(os.environ.get("L2_API_SNAPSHOT", ""))
            require(state.is_absolute() and snapshot == state / "inputs/api.json"
                    and snapshot.is_file() and not snapshot.is_symlink()
                    and snapshot.stat().st_size <= 1024 * LIMIT, "L2H_REPLAY_REFUSED")
            data = unique_json(snapshot.read_bytes())
            require(type(data) is dict and data.get("schema") == "geometry-l2-api-snapshot/1"
                    and type(data.get("responses")) is dict and len(data["responses"]) <= 4096,
                    "L2H_REPLAY_REFUSED")
            self.snapshot = data["responses"]
            self.token = ""
            return
        require(bool(token), "P536L2_CI_READ_TOKEN_REQUIRED")
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, path):
        require(isinstance(path, str) and (path == "" or path.startswith("/"))
                and ".." not in path and "\n" not in path, "P536L2_CI_API_PATH")
        return urllib.request.Request("https://api.github.com/repos/" + REPO + path,
                                      headers={"Authorization": "Bearer " + self.token,
                                               "Accept": "application/vnd.github+json", "User-Agent": "geometry-l2-ci"})

    def __call__(self, path):
        return unique_json(self.read_bytes(path))

    def read_bytes(self, path):
        if self.snapshot is not None:
            return self.replay(path, 8 * LIMIT)
        with self.opener.open(self.request(path), timeout=30) as response:
            raw = response.read(8 * LIMIT + 1)
        require(len(raw) <= 8 * LIMIT, "P536L2_CI_API_SIZE")
        return raw

    def replay(self, path, limit):
        require(path in self.snapshot and type(self.snapshot[path]) is str, "L2H_REPLAY_REFUSED")
        try:
            raw = base64.b64decode(self.snapshot[path], validate=True)
        except (ValueError, TypeError) as error:
            raise Refusal("L2H_REPLAY_REFUSED") from error
        require(len(raw) <= limit, "L2H_REPLAY_REFUSED")
        return raw

    def download(self, artifact):
        artifact_id = artifact.get("id")
        require(type(artifact_id) is int and artifact_id > 0, "P536L2_CI_ARTIFACT_REQUIRED")
        if self.snapshot is not None:
            return self.replay(f"/actions/artifacts/{artifact_id}/zip", LIMIT)
        try:
            response = self.opener.open(self.request(f"/actions/artifacts/{artifact_id}/zip"), timeout=30)
        except urllib.error.HTTPError as error:
            require(error.code == 302, "P536L2_CI_ARTIFACT_DOWNLOAD")
            location = error.headers.get("Location", "")
            parsed = urllib.parse.urlparse(location)
            require(parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password,
                    "P536L2_CI_ARTIFACT_REDIRECT")
            # Only GitHub's authenticated redirect is used. Never forward the
            # Authorization header to the signed artifact download host.
            response = self.opener.open(urllib.request.Request(location, headers={"User-Agent": "geometry-l2-ci"}), timeout=30)
        with response:
            raw = response.read(LIMIT + 1)
        require(len(raw) <= LIMIT, "P536L2_CI_ARTIFACT_SIZE")
        return raw


def main():
    try:
        env = os.environ
        event = unique_json(Path(env["GITHUB_EVENT_PATH"]).read_bytes())
        api = GitHub(env.get("GH_TOKEN", "")) if env.get("GITHUB_EVENT_NAME") == "workflow_dispatch" else None
        context = resolve(env, event, api, api.download if api else None)
        with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            for key, value in context.items():
                require("\n" not in value and "\r" not in value, "P536L2_CI_OUTPUT_LINE")
                output.write(f"{key}={value}\n")
        print(json.dumps(context, sort_keys=True))
        return 0
    except (Refusal, ValueError, KeyError, OSError) as error:
        print("L2 integration context refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
