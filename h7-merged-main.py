"""用 gh 讓第 4 線在包含 #546 的真正 main 重走。--plan 只讀。"""
import argparse
import base64
import hashlib
import json
import subprocess

SLUG = "ZhiQiYang/geometry-axiom"
SOURCE = "9c5932d310dd0902f422eb2319599e39e010559b"
CARRIER = "0ee5db923996ab86d431023c6495272fbb118624"
WORKFLOW = ".github/workflows/h7-reconnect-probe.yml"
ORIGINAL_BLOB = "7f1830bd10b2edd7d4724e9a96a1d24cefbdc5d3"


def api(path, payload=None):
    command = ["gh", "api", f"repos/{SLUG}/{path}"]
    if payload is None:
        return json.loads(subprocess.check_output(command))
    return json.loads(subprocess.check_output(command + ["--method", "POST", "--input", "-"],
                                              input=json.dumps(payload).encode()))


def blob_id(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="顯示受測版本與合併狀態")
    args = parser.parse_args()
    ref = api("git/ref/heads/main")["object"]["sha"]
    pr = api("pulls/546")
    template = api(f"contents/{WORKFLOW}?ref={CARRIER}")
    data = base64.b64decode(template["content"])
    if blob_id(data) != ORIGINAL_BLOB or template["sha"] != ORIGINAL_BLOB:
        raise SystemExit("固定走查工具原件的 Git blob 不符")
    branch = "codex/h7-merged-main-" + ref
    old_branch = "codex/h7-review-browsers-" + SOURCE[:12]
    text = data.decode("utf-8")
    if text.count(old_branch) != 1 or text.count(SOURCE) != 5:
        raise SystemExit("原件的分支或受測版本數量不符")
    new = text.replace(old_branch, branch).replace(SOURCE, ref)
    print(f"main {ref}；#546 {pr['state']}；merged_at {pr['merged_at']}")
    if not pr["merged"] or pr["base"]["ref"] != "main":
        if args.plan:
            print("待 #546 合入 main，尚無可派送的合後走查。")
            return
        raise SystemExit("#546 尚未合入 main")
    merged = pr["merge_commit_sha"]
    compare = api(f"compare/{merged}...{ref}?per_page=1")
    if compare["merge_base_commit"]["sha"] != merged:
        raise SystemExit("這個 main 沒有包含 #546 的合併提交")
    if args.plan:
        print(f"可派送至 {branch}。")
        return
    existing = [r for r in api("git/matching-refs/heads/" + branch) if r["ref"] == "refs/heads/" + branch]
    if existing:
        commit = existing[0]["object"]["sha"]
        obj = api("git/commits/" + commit)
        check = api(f"compare/{ref}...{commit}")
        changed = [(f["filename"], f["sha"]) for f in check["files"]]
        if [p["sha"] for p in obj["parents"]] != [ref] or changed != [(WORKFLOW, blob_id(new.encode()))]:
            raise SystemExit("同名診斷分支已存在，內容與本次走查不同")
    else:
        parent = api("git/commits/" + ref)
        tree = api("git/trees", {"base_tree": parent["tree"]["sha"], "tree": [
            {"path": WORKFLOW, "mode": "100644", "type": "blob", "content": new}]})
        commit = api("git/commits", {"tree": tree["sha"], "parents": [ref],
                                     "message": "Verify the H7 walkthrough on merged main"})["sha"]
        if api("git/ref/heads/main")["object"]["sha"] != ref:
            raise SystemExit("main 已前進，請以新 main 再執行")
        api("git/refs", {"ref": "refs/heads/" + branch, "sha": commit})
    print(f"受測 {ref}，載具 {commit}。")
    print("gh run list -R", SLUG, "--branch", branch, "--event push")


if __name__ == "__main__":
    main()
