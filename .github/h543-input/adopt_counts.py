"""在乾淨候選 checkout 呼叫原套件／畫布採入器，並以 Git bundle 交付。"""
from pathlib import Path
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = Path.cwd()
PRODUCT = os.environ["SOURCE"]
OUT = Path(os.environ["RUNNER_TEMP"]) / "h543-costs"
OUT.mkdir(exist_ok=True)
DECLARATIONS = Path(__file__).with_name("receipt-ids.json")
REPO = "ZhiQiYang/geometry-axiom"


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf8").strip()


def run(args, log):
    with (OUT / log).open("wb") as handle:
        result = subprocess.run(args, stdout=handle, stderr=subprocess.STDOUT)
    if result.returncode:
        print((OUT / log).read_text("utf8", errors="replace"))
        result.check_returncode()


def api(path):
    return subprocess.check_output(["gh", "api", "repos/" + REPO + "/" + path])


def prepare_existing_measurement():
    # 先保留雙檔宣告。用原 initializer 產生合法的待量測模式，然後逐欄驗回原執行契約。
    name = "node:derived_host_presentation"
    directory = ROOT / "tests/suites.d"
    target = directory / "node__derived_host_presentation.json"
    old = target.read_bytes()
    record = json.loads(old)
    assert record["expected"] == {"mode": "count", "count": 31, "unit": "node test"}
    assert len(record["files"]) == 2
    historical_api = json.loads(api("contents/tests/suites.d/node__derived_host_presentation.json?ref=199dfce83ebfb078f927e847884ec4c630246a09"))
    import base64
    history = base64.b64decode(historical_api["content"])
    backup = OUT / "old-declaration.json"
    target.rename(backup)
    try:
        run(["python3", "-B", "tests/native_registry.py", "--root", ".", "--init-suite", name,
             "--kind", "node-test", "--file", "tests/test_derived_host_presentation.js"], "census-initializer.log")
        generated = json.loads(target.read_bytes())
        sys.path.insert(0, str(ROOT / "tests"))
        import native_registry
        prepared = native_registry.canonical_bytes(dict(record, expected=generated["expected"]))
        assert prepared == history, "歷史雙檔契約或合法 pending 並不相同"
        target.write_bytes(prepared)
        loaded = {r["name"]:r for r in native_registry.load_registry(ROOT, allow_pending=True)}
        assert loaded[name] == json.loads(history)
    except BaseException:
        target.write_bytes(old)
        raise
    git("add", "--", target.relative_to(ROOT).as_posix())
    assert git("diff", "--cached", "--name-only") == target.relative_to(ROOT).as_posix()
    git("-c", "user.name=Codex", "-c", "user.email=codex@users.noreply.github.com", "commit",
        "-m", "Declare the unchanged A1 two-file suite pending remeasurement")


def main():
    assert git("rev-parse", "HEAD") == PRODUCT and not git("status", "--porcelain")
    receipts = json.loads(DECLARATIONS.read_text("utf8"))
    adopted = []
    for item in receipts:
        name, run_id, job, aid = (item[k] for k in ("name", "run_id", "job_id", "artifact_id"))
        assert item["source"] == PRODUCT and item["conclusion"] == "success"
        metadata = json.loads(api(f"actions/artifacts/{aid}"))
        original = api(f"actions/artifacts/{aid}/zip")
        digest = "sha256:" + hashlib.sha256(original).hexdigest()
        assert digest == metadata["digest"] == item["archive_sha256"]
        assert metadata["workflow_run"]["id"] == run_id and metadata["workflow_run"]["head_sha"] == PRODUCT
        if name.startswith("py:") or name.startswith("node:"):
            with zipfile.ZipFile(io.BytesIO(original)) as z:
                report = json.loads(z.read("report.json"))
            assert report["commit_sha"] == PRODUCT and report["selected"] == [name] and len(report["rows"]) == 1
            row = report["rows"][0]
            seconds = row["seconds"]
            # 留 20% 或最少 1 秒規劃餘裕。此列絕非測試時限或秒數原件。
            upper = math.ceil(max(seconds * 1.2, seconds + 1) * 1000)
            if name == "node:derived_host_presentation":
                # 原歷史測試以 30 秒為該套資料的規劃上界。
                previous = json.loads((ROOT / "tests/native-costs.d/node__derived_host_presentation.json").read_text("utf8"))
                upper = previous["planning_upper_ms"]
                assert upper == 30000 and seconds * 1000 < upper, ("R205D_EXISTING_PLANNING_BOUND", seconds, upper)
            stage = OUT / ("generated-" + name.replace(":", "-"))
            run(["python3", "-B", "tests/native_registry.py", "--root", ".", "--out", str(stage),
                 "--import-suite", name, "--run-id", str(run_id), "--job-id", str(job), "--artifact-id", str(aid),
                 "--member", "report.json", "--planning-upper-ms", str(upper)], name.replace(":", "-") + ".log")
            for generated in (p for p in stage.rglob("*") if p.is_file()):
                rel = generated.relative_to(stage)
                assert rel.parent.as_posix() in {"tests/suites.d", "tests/native-costs.d", "tests/registry-evidence/native"}
                target = ROOT / rel
                if rel.parent.as_posix() == "tests/registry-evidence/native" and target.exists():
                    assert target.read_bytes() == generated.read_bytes()
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(generated, target)
            adopted.append(dict(suite=name, total=row["total"], seconds=seconds, planning_upper_ms=upper,
                                original=digest, artifact=aid, run=run_id))
        else:
            assert name == "P5091"
            temp = OUT / f"{aid}.zip"
            temp.write_bytes(original)
            run(["node", "geometry-web/canvas_registry.js", "import-cost", "--id", name,
                 "--artifact", str(temp), "--artifact-id", str(aid)], name + ".log")
            adopted.append(dict(section=name, artifact=aid, original=digest, run=run_id))
    paths = ["tests/suites.d", "tests/native-costs.d", "tests/registry-evidence/native",
             "geometry-web/canvas-registry", "geometry-web/cdp_sections.d"]
    git("add", "--", *paths)
    changes = git("diff", "--cached", "--name-status", "--no-renames").splitlines()
    print("\n".join(changes))
    assert changes and not git("ls-files", "--others", "--exclude-standard") and not git("diff", "--name-only")
    git("-c", "user.name=Codex", "-c", "user.email=codex@users.noreply.github.com", "commit",
        "-m", "Record measured H1 suite and canvas costs")
    intake_commit = git("rev-parse", "HEAD")
    if os.environ.get("BOOTSTRAP_EXISTING") == "yes":
        prepare_existing_measurement()
    tip = git("rev-parse", "HEAD")
    git("update-ref", "refs/heads/h543-imported-costs", tip)
    git("bundle", "create", str(OUT / "result.bundle"), "refs/heads/h543-imported-costs", "^" + PRODUCT)
    objects = [row.split(" ", 1)[0] for row in git("rev-list", "--objects", tip, "^" + PRODUCT).splitlines()]
    with (OUT / "result.pack").open("wb") as pack:
        subprocess.run(["git", "pack-objects", "--revs", "--stdout", "--no-reuse-delta", "--no-reuse-object", "--window=0"],
                       input=(tip + "\n^" + PRODUCT + "\n").encode("ascii"), stdout=pack, check=True)
    verification = Path(os.environ["RUNNER_TEMP"]) / "empty-pack-receiver.git"
    git("init", "--bare", "--quiet", str(verification))
    with (OUT / "result.pack").open("rb") as pack:
        proof = subprocess.check_output(["git", "-C", str(verification), "index-pack", "--stdin"], stdin=pack).decode("ascii").strip()
    assert all(git("-C", str(verification), "cat-file", "-t", obj) in {"tree", "blob", "commit"} for obj in objects)
    full_changes = git("diff", "--no-renames", "--name-status", PRODUCT, tip).splitlines()
    summary = dict(parent=PRODUCT, head=tip, intake_commit=intake_commit, tree=git("rev-parse", "HEAD^{tree}"), paths=full_changes,
                   imports=adopted, status=git("status", "--porcelain"), pack_objects=objects, empty_index_pack=proof,
                   pack_sha256=hashlib.sha256((OUT / "result.pack").read_bytes()).hexdigest())
    (OUT / "adopted.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), "utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
