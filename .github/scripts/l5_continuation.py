"""Pinned PR continuation; credential-free preparation, independent publication."""
from __future__ import annotations
import argparse
import base64
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import evidence_train as train

REPOSITORY = "ZhiQiYang/geometry-axiom"
REPOSITORY_NODE_ID = "R_kgDOUfdcjA"  # GitHub repository 1375165580; not an input.
OWNER = "ZhiQiYang"
REMOTE = "https://github.com/" + REPOSITORY + ".git"
SCHEMA = "geometry-l5-snapshot/1"
PACKAGE_SCHEMA = "geometry-l5-package/1"
PROTECTED = (".github/workflows", ".github/actions", ".github/prompts", ".github/scripts")
require = train.require


@contextlib.contextmanager
def without_credentials():
    original = dict(os.environ)
    clean = {"PATH": os.defpath, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
             "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
    if "TMPDIR" in original:
        clean["TMPDIR"] = str(train.no_symlinks(original["TMPDIR"]))
    try:
        os.environ.clear()
        os.environ.update(clean)
        yield
    finally:
        os.environ.clear()
        os.environ.update(original)


def protected(path):
    folded = path.casefold()
    return path.rsplit("/", 1)[-1].casefold() == "公理層.md".casefold() or any(
        folded == item.casefold() or folded.startswith(item.casefold() + "/") for item in PROTECTED)


def branch(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value)
            and len(value) <= 200 and not value.endswith(("/", "."))
            and ".." not in value and "//" not in value
            and all(part and not part.startswith(".") and not part.endswith(".lock") for part in value.split("/"))
            and value.casefold() != "main", "L5_TARGET", "unsafe/main target branch")
    return value


def validate_snapshot(value):
    require(isinstance(value, dict) and value.get("schema") == SCHEMA
            and value.get("repository") == REPOSITORY
            and isinstance(value.get("main"), str) and train.SHA40.fullmatch(value["main"])
            and isinstance(value.get("prs"), list), "L5_SNAPSHOT", "invalid fixed snapshot")
    seen = set()
    for row in value["prs"]:
        require(isinstance(row, dict) and type(row.get("number")) is int
                and row["number"] > 0 and row["number"] not in seen
                and isinstance(row.get("head"), str) and train.SHA40.fullmatch(row["head"])
                and all(isinstance(row.get(key), str) for key in ("head_repo", "ref", "base_ref"))
                and row.get("state") == "open", "L5_SNAPSHOT", "invalid PR identity")
        seen.add(row["number"])
    return value


def selected(value, snapshot, mode="resume"):
    available = {row["number"]: row for row in snapshot["prs"]}
    if value == "all":
        require(mode != "train", "L5_ORDER", "train needs explicit ordered PR numbers")
        return list(available)
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*(,[1-9][0-9]*)*", value),
            "L5_SELECTION", "expected all or comma-separated positive PR numbers")
    numbers = [int(item) for item in value.split(",")]
    require(len(set(numbers)) == len(numbers) and set(numbers) <= set(available),
            "L5_SELECTION", "duplicate or unavailable PR")
    return numbers


def api(path, token=None, method="GET", body=None):
    require(isinstance(path, str) and path.startswith("/") and ".." not in path, "L5_API", "invalid API path")
    endpoint = "https://api.github.com/graphql" if path == "/graphql" else "https://api.github.com/repos/" + REPOSITORY + path
    request = urllib.request.Request(endpoint,
        data=None if body is None else train.encoded(body), method=method,
        headers={"Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "User-Agent": "geometry-l5", "X-GitHub-Api-Version": "2026-03-10"})
    if token:
        request.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
    require(len(raw) <= 32 * 1024 * 1024, "L5_API", "response too large")
    return train.decoded(raw) if raw else None


def capture(token=None):
    main = api("/git/ref/heads/main", token)["object"]["sha"]
    rows = []
    for page in range(1, 101):
        batch = api("/pulls?state=open&sort=created&direction=asc&per_page=100&page=" + str(page), token)
        require(isinstance(batch, list), "L5_API", "PR list was not an array")
        for item in batch:
            rows.append({"number": item["number"], "head": item["head"]["sha"], "ref": item["head"]["ref"],
                "head_repo": (item["head"].get("repo") or {}).get("full_name", ""),
                "base_ref": item["base"]["ref"], "state": item["state"], "draft": item.get("draft", False)})
        if len(batch) < 100:
            break
    else:
        raise train.TrainError("L5_API: pagination exceeded safe bound")
    require(api("/git/ref/heads/main", token)["object"]["sha"] == main, "L5_DRIFT", "main moved during capture")
    return validate_snapshot({"schema": SCHEMA, "repository": REPOSITORY, "main": main, "prs": rows})


def load_json(path):
    path = train.no_symlinks(path)
    require(path.is_file() and path.stat().st_size <= 32 * 1024 * 1024, "L5_INPUT", "missing/oversized JSON")
    return train.decoded(path.read_bytes())


def save_json(path, value):
    train.write_regular(path, train.encoded(value))


def fetch_inputs(root, snapshot):
    root = train.no_symlinks(root)
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").exists():
        train.git(root, "init", "-q")
    revisions = list(dict.fromkeys([snapshot["main"]] + [row["head"] for row in snapshot["prs"]
                                                          if row["head_repo"] == REPOSITORY]))
    train.git(root, "fetch", "-q", "--no-tags", "--no-write-fetch-head", REMOTE, *revisions)
    return revisions


def ancestor(root, before, after):
    result = train.git(root, "merge-base", "--is-ancestor", before, after, check=False)
    require(result.returncode in (0, 1), "L5_ANCESTRY", "cannot establish ancestry")
    return result.returncode == 0


def changed(root, before, after):
    raw = train.git(root, "diff", "--name-only", "--no-renames", "-z", before, after, "--").stdout
    return [train.safe_relative(item.decode("utf-8")) for item in raw.split(b"\0") if item]


def protected_changes(root, before, after):
    return [path for path in changed(root, before, after) if protected(path)]


def legacy_refs(root, revision):
    result = []
    for path, (_, oid) in train.tree_entries(root, revision, train.MUTATIONS + "refs").items():
        if path.endswith("/format.json"):
            continue
        row = train.decoded(train.blob(root, oid))
        if isinstance(row, dict) and row.get("schema") == "geometry-mutation-record-selector/2":
            continue
        result.append(path)
    return sorted(result)


def dependencies(root, snapshot):
    main = snapshot["main"]
    rows = [row for row in snapshot["prs"] if row["head_repo"] == REPOSITORY]
    histories, first = {}, {}
    for row in rows:
        histories[row["number"]] = set(train.git_text(root, "rev-list", row["head"], "--not", main).splitlines())
        first[row["number"]] = train.git_text(root, "rev-list", "--first-parent", row["head"], "--not", main).splitlines()
    result = {row["number"]: [] for row in rows}
    for row in rows:
        for other in rows:
            if (row["number"] == other["number"] or other["base_ref"] == row["ref"]
                    or ancestor(root, other["head"], row["head"])):
                continue
            common = next((oid for oid in first[other["number"]] if oid in histories[row["number"]]), None)
            explicit = row["base_ref"] == other["ref"]
            if common is not None or explicit:
                result[row["number"]].append({"pr": other["number"], "current_head": other["head"],
                    "shared_old_commit": common, "kind": "declared-base-advanced" if explicit else "shared-unmerged-history",
                    "semantic_regression_proved": False})
    return result


def new_repository(source, root, revisions, *, report_only=False):
    root.mkdir()
    train.git(root, "init", "-q")
    source = train.no_symlinks(source)
    if report_only:
        # An ephemeral report borrows object bytes. New merge objects, refs and
        # index stay here; no source config/hooks are copied. Git may freshen an
        # existing alternate object's mtime unless the source mount is read-only.
        # Prepared/published repositories still transfer their own full objects.
        objects = train.no_symlinks(train.git_text(source, "rev-parse", "--path-format=absolute", "--git-path", "objects"))
        require(objects.is_dir() and "\n" not in str(objects) and "\r" not in str(objects),
                "L5_OBJECTS", "unsafe object directory")
        train.write_regular(root / ".git/objects/info/alternates", (str(objects) + "\n").encode("utf-8"))
    else:
        train.git(root, "fetch", "-q", "--no-tags", "--no-write-fetch-head",
                  str(source), *list(dict.fromkeys(revisions)))
    for oid in revisions:
        require(train.git_text(root, "cat-file", "-t", oid) == "commit", "L5_INPUT", "not a commit")
        if not report_only:
            train.preflight_tree(root, oid)


def _report(root, snapshot, selection):
    numbers = selected(selection, snapshot)
    by_number = {row["number"]: row for row in snapshot["prs"]}
    main, stacks, rows = snapshot["main"], dependencies(root, snapshot), []
    for number in numbers:
        item = by_number[number]
        row = {"pr": number, "head": item["head"], "branch": item["ref"], "base_ref": item["base_ref"],
               "automatic": False, "formal_ci": "未驗", "manual_resolutions": []}
        rows.append(row)
        try:
            require(item["head_repo"] == REPOSITORY, "L5_FORK", "forks are unsupported")
            branch(item["ref"])
            train.preflight_tree(root, item["head"])
            row["legacy_refs"] = legacy_refs(root, item["head"])
            row["stale_dependencies"] = stacks.get(number, [])
            if ancestor(root, item["head"], main):
                row["status"] = "contained-in-main"
                row["close_recommendation"] = "此固定 head 已包含於 main；工具不會關閉 PR"
                continue
            if (ancestor(root, main, item["head"]) and not row["legacy_refs"]
                    and not row["stale_dependencies"]):
                row["status"] = "already-current"
                continue
            inspection = train.inspect_merge(root, item["head"], main)
            row["merge"] = inspection
            row["protected_changes"] = protected_changes(root, item["head"], inspection["tree"])
            source_conflicts = [entry["path"] for entry in inspection["conflicts"]
                                if not entry["path"].startswith(train.EVIDENCE)]
            if source_conflicts:
                row["status"] = "source-conflict"
            elif row["stale_dependencies"]:
                row["status"] = "dependency-advanced"
            elif row["protected_changes"]:
                row["status"] = "protected-change"
            elif row["legacy_refs"]:
                row["status"], row["post_migration_merge"] = "migrate-first", "未驗"
            elif not inspection["clean"]:
                row["status"] = "evidence-conflict"
            else:
                row["status"], row["automatic"] = "git-clean", True
            row["native_canvas_declarations"] = train.measurement_declarations(root, item["head"])
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            row["status"], row["error"] = "blocked", str(error)
    return {"schema": "geometry-l5-report/1", "repository": REPOSITORY, "main": main, "rows": rows,
            "published": False, "merge_ready": False, "review_required": True,
            "mutation_architecture_freshness": "未驗"}


def report(source, snapshot, selection):
    validate_snapshot(snapshot)
    with tempfile.TemporaryDirectory(prefix="l5-report-") as temporary:
        work = Path(temporary) / "repo"
        revisions = [snapshot["main"]] + [row["head"] for row in snapshot["prs"] if row["head_repo"] == REPOSITORY]
        new_repository(source, work, revisions, report_only=True)
        return _report(work, snapshot, selection)


def markdown(value):
    lines = ["# L5 接續報告", "", "固定 main：" + value["main"], "",
             "| PR | 固定 head | 分類 | 可自動準備 |", "|---|---|---|---|"]
    for row in value["rows"]:
        lines.append("| #" + str(row["pr"]) + " | " + row["head"] + " | " + row["status"] + " | " +
                     ("是，仍須正式守門" if row["automatic"] else "否") + " |")
    lines += ["", "完整區塊、三側 blob、疊片與受保護路徑見 JSON。",
              "未自動解衝突或關閉 PR；freshness、正式 CI、成本與獨立終審不能由此報告代替。", ""]
    return "\n".join(lines)


def ordered_members(snapshot, numbers):
    by_number = {row["number"]: row for row in snapshot["prs"]}
    rows = [by_number[number] for number in numbers]
    require(all(row["head_repo"] == REPOSITORY for row in rows), "L5_FORK", "same-repository PRs only")
    for row in rows:
        branch(row["ref"])
    require(len({row["ref"] for row in rows}) == len(rows), "L5_TARGET", "duplicate target branch")
    return rows


def dependency_gate(root, snapshot, numbers):
    stacks, preceding = dependencies(root, snapshot), set()
    for number in numbers:
        missing = [item for item in stacks.get(number, []) if item["pr"] not in preceding]
        require(not missing, "L5_STACK", "advanced/shared dependencies need review or earlier members: " +
                json.dumps(missing, ensure_ascii=False))
        preceding.add(number)


def check_scope(root, baseline, prefixes):
    for prefix in prefixes:
        paths = protected_changes(root, baseline, prefix["head"])
        require(not paths, "L5_PROTECTED", ", ".join(paths))
        train.preflight_tree(root, prefix["head"])


def target_name(mode, rows, main, run_id):
    if mode == "resume":
        require(len(rows) == 1, "L5_TARGET", "resume needs one branch")
        return branch(rows[0]["ref"])
    require(re.fullmatch(r"[1-9][0-9]*(?:-[1-9][0-9]*)?", run_id or ""), "L5_TARGET", "numeric run ID required")
    return branch("l5/train/" + run_id + "-" + main[:12])


def migration_commits(work, main, members, stage):
    """The main judge reads copied evidence stores; never import candidate code."""
    train.git(work, "checkout", "-q", "--detach", main)
    prepared, originals, details = [], {}, []
    for index, (number, head) in enumerate(members):
        folder, overlay = stage / ("migration-" + str(index)), stage / ("overlay-" + str(index))
        snapshot = train.migrated_snapshot(work, train.preflight_tree(work, head), folder)
        overlay.mkdir()
        tree = train.overlay_tree(work, head, snapshot, overlay)
        prepared_head = head
        if tree != train.git_text(work, "rev-parse", head + "^{tree}"):
            paths = changed(work, head, tree)
            require(paths and all(path.startswith(train.MUTATIONS) for path in paths),
                    "L5_MIGRATION_SCOPE", "migration changed non-mutation files")
            message = train.encoded({"kind": "L5 immutable evidence migration", "head": head,
                                     "main": main, "freshness_recertified": False})
            prepared_head = train.git_text(work, "commit-tree", tree, "-p", head, input=message)
        prepared.append((number, prepared_head))
        originals[number] = head
        details.append({"pr": number, "original_head": head, "prepared_head": prepared_head,
                        "migration_commit": prepared_head if prepared_head != head else None})
        train.assert_clean(work, main)
        shutil.rmtree(folder)
        shutil.rmtree(overlay)
    return prepared, originals, details


def prepare_one(source, snapshot, numbers, mode, output, run_id):
    rows = ordered_members(snapshot, numbers)
    main = snapshot["main"]
    members = [(row["number"], row["head"]) for row in rows]
    destination = train.no_symlinks(output)
    require(not destination.exists(), "L5_OUTPUT", "output exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="l5-prepare-") as temporary:
        stage, work = Path(temporary), Path(temporary) / "inputs"
        dependency_gate(source, snapshot, numbers)
        new_repository(source, work, [main] + [head for _, head in members])
        prepared, originals, migrations = migration_commits(work, main, members, stage)
        candidate = stage / "candidate"
        result = train.assemble(work, main, prepared, candidate, original_heads=originals)
        candidate_repo = candidate / "repo"
        baseline = rows[0]["head"] if mode == "resume" else main
        check_scope(candidate_repo, baseline, result["prefixes"])
        target = target_name(mode, rows, main, run_id)
        require(ancestor(candidate_repo, baseline, result["final_head"]), "L5_FAST_FORWARD", "not a descendant")
        train.git(candidate_repo, "update-ref", "refs/heads/l5-candidate", result["final_head"])
        destination.mkdir()
        bundle = destination / "candidate.bundle"
        train.git(candidate_repo, "bundle", "create", str(bundle), "refs/heads/l5-candidate",
                  *["^" + oid for oid in dict.fromkeys([main] + [head for _, head in members])])
        manifest = {"schema": PACKAGE_SCHEMA, "repository": REPOSITORY, "main": main, "mode": mode,
                    "numbers": numbers, "target": target, "old": rows[0]["head"] if mode == "resume" else None,
                    "new": result["final_head"], "tree": result["final_tree"], "migrations": migrations,
                    "members": members, "prefixes": result["prefixes"], "run_id": run_id,
                    "bundle_sha256": train.digest(bundle.read_bytes()), "merge_ready": False, "review_required": True}
        save_json(destination / "package.json", manifest)
        shutil.copyfile(candidate / "review.md", destination / "review.md")
        return manifest


def prepare(source, snapshot, selection, mode, output, run_id):
    require(mode in ("resume", "train"), "L5_MODE", "invalid preparation mode")
    numbers = selected(selection, snapshot, mode)
    root = train.no_symlinks(output)
    require(not root.exists(), "L5_OUTPUT", "output directory exists")
    root.mkdir(parents=True)
    overview = report(source, snapshot, selection)
    save_json(root / "report.json", overview)
    train.write_regular(root / "report.md", markdown(overview).encode("utf-8"))
    statuses = {row["pr"]: row for row in overview["rows"]}
    groups = [numbers] if mode == "train" else [[number] for number in numbers]
    accepted, refused = [], []
    for group in groups:
        identifier = "train" if mode == "train" else str(group[0])
        try:
            if mode == "resume":
                require(statuses[group[0]]["status"] in ("git-clean", "migrate-first"),
                        "L5_NOT_READY", statuses[group[0]]["status"])
            package = prepare_one(source, snapshot, group, mode, root / identifier, run_id)
            accepted.append({"directory": identifier, "numbers": group, "new": package["new"]})
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            shutil.rmtree(root / identifier, ignore_errors=True)
            failure = {"numbers": group, "error": str(error)}
            if hasattr(error, "inspection"):
                failure["inspection"] = error.inspection
            refused.append(failure)
    index = {"schema": "geometry-l5-index/1", "snapshot": snapshot, "mode": mode,
             "selection": selection, "run_id": run_id, "accepted": accepted, "refused": refused,
             "published": False, "merge_ready": False}
    save_json(root / "index.json", index)
    return index


def replay_data(source, snapshot, numbers, mode, run_id, work, stage):
    """Reconstruct from main code/data only; do not run any prefix judge."""
    rows = ordered_members(snapshot, numbers)
    main = snapshot["main"]
    members = [(row["number"], row["head"]) for row in rows]
    dependency_gate(source, snapshot, numbers)
    new_repository(source, work, [main] + [head for _, head in members])
    prepared, originals, migrations = migration_commits(work, main, members, stage)
    current, owners, snapshots = {}, {}, {}
    for index, revision in enumerate(dict.fromkeys([main] + [head for _, head in prepared])):
        folder = stage / ("replay-store-" + str(index))
        snapshots[revision] = train.migrated_snapshot(work, train.preflight_tree(work, revision), folder)
        shutil.rmtree(folder)
        train.assert_clean(work, main)
    train.union_snapshot(current, snapshots[main], owners, main)
    previous, prefixes = main, []
    for index, (number, head) in enumerate(prepared, 1):
        train.union_snapshot(current, snapshots[head], owners, head)
        inspection = train.inspect_merge(work, previous, head)
        require(inspection["clean"], "L5_REPLAY_CONFLICT", "normal Git merge is not clean")
        overlay = stage / ("replay-overlay-" + str(index))
        overlay.mkdir()
        tree = train.overlay_tree(work, inspection["tree"], current, overlay)
        train.preflight_tree(work, tree)
        parents = list(dict.fromkeys((previous, originals[number], head)))
        arguments = ["commit-tree", tree]
        for parent in parents:
            arguments += ["-p", parent]
        message = train.encoded({"kind": "unreviewed evidence train prefix", "main": main,
            "members": [{"pr": n, "head": h} for n, h in members[:index]]})
        commit = train.git_text(work, *arguments, input=message)
        prefixes.append({"head": commit, "tree": tree, "parents": parents})
        previous = commit
        shutil.rmtree(overlay)
    baseline = rows[0]["head"] if mode == "resume" else main
    check_scope(work, baseline, prefixes)
    require(ancestor(work, baseline, previous), "L5_FAST_FORWARD", "not fast-forward")
    return {"new": previous, "tree": prefixes[-1]["tree"], "prefixes": prefixes, "migrations": migrations,
            "target": target_name(mode, rows, main, run_id), "old": rows[0]["head"] if mode == "resume" else None}


def snapshot_matches(before, after, numbers):
    validate_snapshot(before)
    validate_snapshot(after)
    require(before["main"] == after["main"], "L5_DRIFT", "main advanced")
    old, new = ({row["number"]: row for row in value["prs"]} for value in (before, after))
    require(set(old) == set(new), "L5_DRIFT", "open PR census changed")
    for number in old:
        require(all(old[number][key] == new[number][key] for key in ("head", "ref", "head_repo", "base_ref", "state")),
                "L5_DRIFT", "PR moved/closed/changed repository: #" + str(number))


def verify_package(package, expected, snapshot, numbers, mode, run_id):
    require(isinstance(package, dict) and package.get("schema") == PACKAGE_SCHEMA
            and package.get("repository") == REPOSITORY and package.get("main") == snapshot["main"]
            and package.get("mode") == mode and package.get("numbers") == numbers
            and package.get("run_id") == run_id, "L5_PACKAGE", "package identity differs")
    for key in ("new", "tree", "target", "old", "migrations"):
        require(package.get(key) == expected[key], "L5_REPLAY", "replay differs: " + key)
    require(isinstance(package.get("prefixes"), list) and len(package["prefixes"]) == len(expected["prefixes"]),
            "L5_REPLAY", "prefix coverage differs")
    for supplied, actual in zip(package["prefixes"], expected["prefixes"]):
        require(isinstance(supplied, dict)
                and all(supplied.get(key) == actual[key] for key in ("head", "tree", "parents")),
                "L5_REPLAY", "prefix tree/parents differ")
    require(package.get("merge_ready") is False and package.get("review_required") is True,
            "L5_PACKAGE", "preparation is not merge approval")


def upload_objects(work, head, inputs, token):
    """Only independently reconstructed objects; no ref is changed here."""
    commits = train.git_text(work, "rev-list", "--reverse", "--topo-order", head, "--not", *inputs).splitlines()
    known_blobs = set()
    for commit in commits:
        parents = train.git_text(work, "show", "-s", "--format=%P", commit).split()
        require(parents, "L5_PARENTS", "unexpected root commit")
        before, after = train.tree_entries(work, parents[0]), train.tree_entries(work, commit)
        tree_items = []
        for path in sorted(set(before) | set(after)):
            if before.get(path) == after.get(path):
                continue
            if path not in after:
                tree_items.append({"path": path, "mode": before[path][0], "type": "blob", "sha": None})
                continue
            mode, oid = after[path]
            if oid not in known_blobs:
                created = api("/git/blobs", token, "POST", {
                    "content": base64.b64encode(train.blob(work, oid)).decode("ascii"), "encoding": "base64"})
                require(created.get("sha") == oid, "L5_OBJECT", "blob identity changed")
                known_blobs.add(oid)
            tree_items.append({"path": path, "mode": mode, "type": "blob", "sha": oid})
        tree = train.git_text(work, "rev-parse", commit + "^{tree}")
        if tree_items:
            created = api("/git/trees", token, "POST", {
                "base_tree": train.git_text(work, "rev-parse", parents[0] + "^{tree}"), "tree": tree_items})
            require(created.get("sha") == tree, "L5_OBJECT", "tree identity changed")
        raw = train.git(work, "cat-file", "commit", commit).stdout
        identity = {"name": "Geometry evidence train", "email": "evidence-train@example.invalid",
                    "date": "2000-01-01T00:00:00+00:00"}
        created = api("/git/commits", token, "POST", {"message": raw.split(b"\n\n", 1)[1].decode("utf-8"),
                      "tree": tree, "parents": parents, "author": identity, "committer": identity})
        require(created.get("sha") == commit, "L5_OBJECT", "commit identity changed")


def publish_ref(package, token):
    target = branch(package["target"])
    require(package["mode"] in ("train", "resume"), "L5_MODE", "invalid publication mode")
    require(isinstance(package.get("new"), str) and train.SHA40.fullmatch(package["new"])
            and package["new"] != "0" * 40, "L5_NEW_HEAD", "nonzero full new commit required")
    if package["mode"] == "resume":
        require(isinstance(package.get("old"), str) and train.SHA40.fullmatch(package["old"])
                and package["old"] != "0" * 40, "L5_EXPECTED_OLD", "nonzero full expected old commit required")
        mutation_id = "l5:" + target + ":" + package["old"] + ":" + package["new"]
        values = {"repositoryId": REPOSITORY_NODE_ID, "clientMutationId": mutation_id,
            "refUpdates": [{"name": "refs/heads/" + target,
            "beforeOid": package["old"], "afterOid": package["new"], "force": False}]}
    try:
        if package["mode"] == "train":
            result = api("/git/refs", token, "POST", {"ref": "refs/heads/" + target, "sha": package["new"]})
        else:
            # GitHub checks beforeOid and fast-forward in one atomic update.
            # Never downgrade to REST PATCH or retry with a freshly read old.
            result = api("/graphql", token, "POST", {
                "query": "mutation L5Update($input: UpdateRefsInput!) { updateRefs(input: $input) { clientMutationId } }",
                "variables": {"input": values}})
    except urllib.error.HTTPError as error:
        rejected = error.code in (400, 401, 403, 404, 409, 422)
        return {"target": target, "head": package["new"], "published": False if rejected else None,
                "outcome": "rejected" if rejected else "unknown", "error": "HTTP " + str(error.code)}
    except (OSError, ValueError) as error:
        return {"target": target, "head": package["new"], "published": None, "outcome": "unknown", "error": str(error)}
    if package["mode"] == "resume":
        data = result.get("data") if isinstance(result, dict) else None
        updated = data.get("updateRefs") if isinstance(data, dict) else None
        confirmed = (isinstance(result, dict) and not result.get("errors")
                     and isinstance(updated, dict) and updated.get("clientMutationId") == mutation_id)
        return {"target": target, "head": package["new"], "published": True if confirmed else None,
                "outcome": "accepted" if confirmed else "unknown"}
    returned_object = result.get("object") if isinstance(result, dict) else None
    confirmed = isinstance(returned_object, dict) and returned_object.get("sha") == package["new"]
    return {"target": target, "head": package["new"], "published": True if confirmed else None,
            "outcome": "accepted" if confirmed else "unknown"}

def authorize(environment, main):
    require(environment.get("GITHUB_REPOSITORY") == REPOSITORY
            and environment.get("GITHUB_REPOSITORY_OWNER_ID") == "59477728"
            and environment.get("GITHUB_ACTOR") == OWNER
            and environment.get("GITHUB_TRIGGERING_ACTOR") == OWNER
            and environment.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and environment.get("GITHUB_REF") == "refs/heads/main"
            and environment.get("GITHUB_WORKFLOW_REF") ==
                REPOSITORY + "/.github/workflows/l5-continuation.yml@refs/heads/main"
            and environment.get("GITHUB_SHA") == main, "L5_OWNER", "owner dispatch/rerun of fixed main only")


def package_groups(index, snapshot, selection, mode, run_id):
    numbers = selected(selection, snapshot, mode)
    require(isinstance(index, dict) and mode in ("resume", "train")
            and index.get("schema") == "geometry-l5-index/1" and index.get("snapshot") == snapshot
            and index.get("mode") == mode and index.get("selection") == selection
            and index.get("run_id") == run_id and isinstance(index.get("accepted"), list)
            and isinstance(index.get("refused"), list),
            "L5_INDEX", "index identity differs")
    groups, covered = [], set()
    for kind in ("accepted", "refused"):
        for row in index[kind]:
            require(isinstance(row, dict) and isinstance(row.get("numbers"), list)
                    and all(type(number) is int for number in row["numbers"]),
                    "L5_INDEX", "invalid " + kind + " target")
            group = row["numbers"]
            require(group == numbers if mode == "train" else len(group) == 1 and group[0] in numbers,
                    "L5_INDEX", "target differs from dispatch input")
            require(not covered.intersection(group), "L5_INDEX", "overlapping/duplicate target")
            covered.update(group)
            if kind == "accepted":
                directory = "train" if mode == "train" else str(group[0])
                require(set(row) == {"directory", "numbers", "new"}
                        and row["directory"] == directory and isinstance(row["new"], str)
                        and train.SHA40.fullmatch(row["new"]), "L5_INDEX", "unsafe accepted target")
                groups.append((directory, group))
            else:
                require(set(row) in ({"numbers", "error"}, {"numbers", "error", "inspection"})
                        and isinstance(row.get("error"), str) and bool(row["error"].strip())
                        and ("inspection" not in row or isinstance(row["inspection"], dict)),
                        "L5_INDEX", "invalid refusal detail")
    require(covered == set(numbers), "L5_INDEX", "selected PR coverage differs")
    return groups


def collect(input_root, output_root, snapshot, selection, mode, run_id):
    """Bounded regular files only; call after the sandbox and its children exit."""
    input_root, output_root = train.no_symlinks(input_root), train.no_symlinks(output_root)
    require(not output_root.exists(), "L5_OUTPUT", "collection output exists")
    index = load_json(input_root / "index.json")
    groups = package_groups(index, snapshot, selection, mode, run_id)
    names = ["index.json", "report.json", "report.md"]
    for directory, _ in groups:
        names += [directory + "/" + name for name in ("package.json", "candidate.bundle", "review.md")]
    for name in names:
        path = train.no_symlinks(input_root / name)
        bound = 512 * 1024 * 1024 if name.endswith(".bundle") else 32 * 1024 * 1024
        require(path.is_file() and path.stat().st_size <= bound, "L5_ARTIFACT", "missing/oversized file: " + name)
    output_root.mkdir()
    for name in names:
        destination = output_root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(input_root / name, destination)


def publish(source, snapshot, selection, mode, run_id, packages, token):
    authorize(os.environ, snapshot["main"])
    require(bool(token), "L5_TOKEN", "short-lived workflow token is required")
    require(mode in ("resume", "train"), "L5_MODE", "report cannot publish")
    index = load_json(packages / "index.json")
    groups = package_groups(index, snapshot, selection, mode, run_id)
    refused = index["refused"]
    accepted = {row["directory"]: row for row in index["accepted"]}
    published = []
    live_expected = train.decoded(train.encoded(snapshot))
    for position, (directory, numbers) in enumerate(groups):
        try:
            snapshot_matches(live_expected, capture(token), numbers)
            package = load_json(packages / directory / "package.json")
            require(isinstance(package, dict) and package.get("new") == accepted[directory]["new"],
                    "L5_INDEX", "package head differs from accepted index")
            with tempfile.TemporaryDirectory(prefix="l5-publisher-") as temporary:
                stage, work = Path(temporary), Path(temporary) / "repo"
                with without_credentials():
                    expected = replay_data(source, snapshot, numbers, mode, run_id, work, stage)
                    verify_package(package, expected, snapshot, numbers, mode, run_id)
                # Never read/import the candidate bundle in this writer.
                # All uploaded objects are reconstructed from original inputs.
                upload_objects(work, expected["new"], [snapshot["main"]] +
                    [row["head"] for row in snapshot["prs"] if row["head_repo"] == REPOSITORY], token)
                snapshot_matches(live_expected, capture(token), numbers)
                outcome = publish_ref({"mode": mode, **expected}, token)
                if outcome["published"] is not True:
                    return {"ok": False, "published": published, "attempt": outcome,
                            "partial_publication": bool(published), "merge_ready": False,
                            "refused": refused, "not_attempted": [group for _, group in groups[position + 1:]]}
                published.append(outcome)
                if mode == "resume":
                    for row in live_expected["prs"]:
                        if row["number"] == numbers[0]:
                            row["head"] = expected["new"]
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return {"ok": False, "published": published, "failed_numbers": numbers,
                    "error": str(error), "partial_publication": bool(published), "merge_ready": False,
                    "refused": refused, "not_attempted": [group for _, group in groups[position + 1:]]}
    return {"ok": not refused, "published": published, "merge_ready": False,
            "refused": refused, "partial_publication": bool(published) and bool(refused), "not_attempted": [],
            "checks": "未驗；GITHUB_TOKEN 觸發的 PR workflows 可能待核准，請查看 PR checks",
            "note": "未建立 PR、未合併、未關閉成員；每個 head 仍須正式 CI 與獨立終審"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("snapshot", "fetch", "report", "prepare", "collect", "publish", "authorize"))
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--packages", type=Path)
    parser.add_argument("--prs", default="all")
    parser.add_argument("--mode", choices=("resume", "train"), default="resume")
    parser.add_argument("--run-id", default="1")
    args = parser.parse_args(argv)
    try:
        token = os.environ.get("GITHUB_TOKEN")
        if args.command == "snapshot":
            value = capture(token)
            save_json(args.snapshot, value)
            print(json.dumps({"main": value["main"], "prs": len(value["prs"])}))
            return 0
        snapshot = validate_snapshot(load_json(args.snapshot))
        if args.command == "authorize":
            authorize(os.environ, snapshot["main"])
            value = {"authorized": True, "main": snapshot["main"]}
        elif args.command == "fetch":
            require(args.repo is not None, "L5_INPUT", "--repo required")
            with without_credentials():
                value = {"fetched": fetch_inputs(args.repo, snapshot)}
        elif args.command == "report":
            require(args.repo is not None and args.output is not None, "L5_INPUT", "repo/output required")
            with without_credentials():
                value = report(args.repo, snapshot, args.prs)
            save_json(args.output, value)
            train.write_regular(args.output.with_suffix(".md"), markdown(value).encode("utf-8"))
        elif args.command == "prepare":
            require(args.repo is not None and args.output is not None, "L5_INPUT", "repo/output required")
            with without_credentials():
                value = prepare(args.repo, snapshot, args.prs, args.mode, args.output, args.run_id)
        elif args.command == "collect":
            require(args.packages is not None and args.output is not None, "L5_INPUT", "packages/output required")
            collect(args.packages, args.output, snapshot, args.prs, args.mode, args.run_id)
            value = {"collected": True}
        else:
            require(args.repo is not None and args.packages is not None, "L5_INPUT", "repo/packages required")
            value = publish(args.repo, snapshot, args.prs, args.mode, args.run_id, args.packages, token)
        print(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0 if value.get("ok", True) else 1
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "published": False, "error": str(error)},
                         ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())


