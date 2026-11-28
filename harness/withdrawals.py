#!/usr/bin/env python3
"""具名撤回：把某一道防線從原文拿掉（複製一份 root 再改），跑對應情境。

用法：withdrawals.py <root> [--logdir DIR] [撤回名…]

每條撤回宣告：
- red：這條撤回要驗的斷言代號（必須全部 FAIL，才算「紅在自己要驗的斷言」＝證明成立）。
- green：撤回後仍必須 PASS 的斷言（另一層防線；轉紅就是發現，照實列出）。
- 其他 FAIL 一律列為「連帶失敗」，不算這條撤回的證明。
- kind：單撤（只拿掉一道防線）或組合（同時拿掉兩層，只證明兩層都拿掉的後果，不是另一個獨立漏洞）。
每個替換目標的出現次數都先核對（不符就整條判失敗，不跑）。驅動器的 exit：全部撤回證明成立且 green 全綠才是 0。
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
ROOT = os.path.abspath(argv.pop(0))
LOGDIR = os.path.join(tempfile.gettempdir(), "withdrawals")
if "--logdir" in argv:
    i = argv.index("--logdir")
    LOGDIR = os.path.abspath(argv[i + 1])
    del argv[i:i + 2]
ONLY = argv
TMP_ROOT = os.environ.get("REPLAY_TMP") or tempfile.gettempdir()
D = ".github/scripts/openai_dispatch.py"
DY = ".github/workflows/openai-dispatch.yml"
W = ".github/workflows/openai-worker.yml"

WREF_CLAUSE = """      ((github.event_name == 'workflow_dispatch' &&
        github.workflow_ref == format('{0}/.github/workflows/openai-worker.yml@refs/heads/main', github.repository)) ||
       ((github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') &&
        github.workflow_ref == format('{0}/.github/workflows/openai-dispatch.yml@refs/heads/main', github.repository)))"""
CREDIT_HALT = (D, "        if event != \"workflow_dispatch\" or args.slot > 1:", "        if False:", 1)
END_REASON_OUT = (W, "          [[ \"$reason\" =~ ^[a-z_]{1,40}$ ]] || reason=\"\"\n", "          reason=\"\"\n", 1)
YAML_STOP = [(DY, f" &&\n      needs.run{n}.outputs.end_reason != 'credit_balance_exhausted'", "", 1) for n in range(1, 6)]

W_LIST = [
    dict(name="DISPATCH_OWNER_TASK_CHECK_REMOVED", kind="單撤", scen=["non-owner"],
         edits=[(D, "            if is_owner(user):\n                tasks.append(c)", "            if True:\n                tasks.append(c)", 1)],
         red=["nonowner.task-not-claimed"], green=["nonowner.batch-requests", "nonowner.prepare-rejects"],
         note="派工層錯認領非擁有者任務；worker prepare 仍拒，本批沒有為它啟動模型（green 驗這點）。不證明非擁有者能啟動模型。"),
    dict(name="DISPATCH_RESULT_AUTHOR_CHECK_REMOVED", kind="單撤", scen=["non-owner"],
         edits=[(D, "if m and (is_bot(user) or is_owner(user)):", "if m:", 1)],
         red=["nonowner.fake-result-ignored"], green=["nonowner.fake-marker-ignored", "nonowner.task-not-claimed"],
         note="只撤結果留言的作者檢查：非擁有者假結果使擁有者任務 T5 被當成已處理。"),
    dict(name="DISPATCH_MARKER_AUTHOR_CHECK_REMOVED", kind="單撤", scen=["non-owner"],
         edits=[(D, "if m and is_bot(user):\n            handled", "if m:\n            handled", 1)],
         red=["nonowner.fake-marker-ignored"], green=["nonowner.fake-result-ignored", "nonowner.task-not-claimed"],
         note="只撤派工標記的作者檢查：非擁有者假標記使擁有者任務 T6 被當成已派。"),
    dict(name="DISPATCH_CAP30_REMOVED", kind="單撤", scen=["cap"],
         edits=[(D, "not (0 < float(cap) <= 30)", "not (0 < float(cap))", 1)],
         red=["cap.refused-marks", "cap.refused-text"], green=["cap.batch-requests", "cap.prepare-rejects"],
         note="派工層把 US$45 交給 worker；worker prepare 仍拒，本批只有合法 T9 的 1 個請求（green）。不是實際以 US$45 執行。"),
    dict(name="DISPATCH_HANDLED_REMOVED", kind="單撤", scen=["all-done"],
         edits=[(D, "        if cid in handled:\n            continue\n", "", 1)],
         red=["alldone.no-pending", "alldone.no-comments", "alldone.no-worker"], green=[],
         note="串行去重（派工層）。R1-1 的交錯由 WORKER_PREPARE_PRIOR_RESULT_CHECK_REMOVED 與情境 race 另驗。"),
    dict(name="DISPATCH_CREDIT_HALT_REMOVED", kind="單撤", scen=["credit"], edits=[CREDIT_HALT],
         red=["credit.next-schedule-halt"], green=["credit.yaml-stop", "credit.no-more-tasks", "credit.one-request"],
         note="跨批停止層：同批仍由 YAML 擋住（green），下一批 schedule 才又派出。"),
    dict(name="WORKER_END_REASON_OUTPUT_REMOVED", kind="單撤", scen=["credit"], edits=[END_REASON_OUT],
         red=["credit.output-contract", "credit.yaml-stop"], green=["credit.no-more-tasks", "credit.one-request", "credit.next-schedule-halt"],
         note="output／YAML 編排契約紅；claim 讀結果留言仍停（green），本批仍只 1 個請求。不能稱單撤就繼續消耗請求。"),
    dict(name="DISPATCH_CREDIT_HALT_AND_YAML_STOP_REMOVED", kind="組合", scen=["credit"], edits=[CREDIT_HALT] + YAML_STOP,
         red=["credit.yaml-stop", "credit.no-more-tasks", "credit.one-request", "credit.next-schedule-halt"], green=["credit.output-contract"],
         note="同時拿掉 claim 層與 YAML 層；只證明兩層都拿掉的後果。"),
    dict(name="WORKER_END_REASON_OUTPUT_AND_DISPATCH_CREDIT_HALT_REMOVED", kind="組合", scen=["credit"], edits=[END_REASON_OUT, CREDIT_HALT],
         red=["credit.output-contract", "credit.yaml-stop", "credit.no-more-tasks", "credit.one-request"], green=[],
         note="同時拿掉 worker output 與 claim 層；只證明兩層都拿掉的後果，不是另一個獨立漏洞。"),
    dict(name="WORKER_WORKFLOW_REF_CHECK_REMOVED", kind="單撤", scen=["triggers"],
         edits=[(W, WREF_CLAUSE, "      (github.event_name == 'workflow_dispatch' || github.event_name == 'schedule')", 4)],
         red=["triggers.evil-caller"], green=["triggers.issue-comment-caller", "triggers.manual-ok", "triggers.tmp-branch"],
         note="只有 main 上其他 workflow 的 workflow_call 入口被打開；issue_comment 與暫時分支仍由事件／ref 條件擋住（green）。"),
    dict(name="WORKER_OWNER_IF_LEFT_AS_DISPATCH_ONLY", kind="單撤", scen=["pending"],
         edits=[(W, WREF_CLAUSE, "      github.event_name == 'workflow_dispatch'", 4)],
         red=["pending.results"], green=["pending.marks", "pending.handled-skip"],
         note="可用性回歸：schedule 認領後 worker 四個 job skipped、沒有結果。不是安全繞過。"),
    dict(name="WORKER_BRANCH_SUFFIX_REMOVED", kind="單撤", scen=["pending"],
         edits=[(W, "${{ contains(github.workflow_ref, '/.github/workflows/openai-dispatch.yml@') && format('openaiworker/{0}-{1}', github.run_id, inputs.task_comment_id) || format('openaiworker/{0}', github.run_id) }}",
                 "openaiworker/${{ github.run_id }}", 1)],
         red=["pending.branch-unique"], green=["pending.results"],
         note="同一派工 run 的兩件分支名相同。重演的 push 是模擬（假模型不 commit），沒有重現真遠端 push 衝突。"),
    dict(name="WORKER_ARTIFACT_SUFFIX_REMOVED", kind="單撤", scen=["artifact", "pending"],
         edits=[(W, "openai-worker-task-${{ steps.task.outputs.comment_id }}", "openai-worker-task", 1),
                (W, "openai-worker-task-${{ needs.prepare.outputs.comment_id }}", "openai-worker-task", 2),
                (W, "openai-worker-output-${{ needs.prepare.outputs.comment_id }}", "openai-worker-output", 4)],
         red=["art.second-upload-ok", "art.second-runs"], green=["art.precondition-delete-failed", "pending.results", "pending.artifacts-deleted"],
         note="刪除正常時名稱可重用，尾碼看不出作用（pending 仍綠）；第 1 件刪除失敗時第 2 件同名上傳衝突、沒有執行。"
              "artifact 服務是模擬（同名即失敗，依 upload-artifact v4 文件），未在真 GitHub 驗。"),
    dict(name="WORKER_PREPARE_PRIOR_RESULT_CHECK_REMOVED", kind="單撤", scen=["race"],
         edits=[(W, "if prior and not rerun:", "if False:", 1)],
         red=["race.prepare-rejects", "race.no-request", "race.late-manual-rejected", "race.late-manual-no-request"],
         green=["race.precondition-stale-claim", "race.rerun-allowed"],
         note="R1-1 修正（e967b1a5 的 prepare 入場重讀結果）。concurrency 群組的真排隊行為本機未驗。"),
    dict(name="WORKER_PREPARE_PRIOR_RESULT_AUTHOR_CHECK_REMOVED", kind="單撤", scen=["non-owner"],
         edits=[(W, "(bot or is_owner(u))", "True", 1)],
         red=["nonowner.t5-executed"], green=["nonowner.fake-result-ignored", "nonowner.task-not-claimed"],
         note="R1-1 修正的作者條件：拿掉後非擁有者假結果能讓 prepare 擋掉擁有者任務 T5（派工層仍照派，green）。"),
]

LINE = re.compile(r"^(PASS|FAIL)  \[([^\]]+)\] (.*)$")
os.makedirs(LOGDIR, exist_ok=True)
bad = 0
for w in W_LIST:
    name = w["name"]
    if ONLY and name not in ONLY:
        continue
    tmp = tempfile.mkdtemp(prefix="wd-", dir=TMP_ROOT)
    shutil.copytree(os.path.join(ROOT, ".github"), os.path.join(tmp, ".github"))
    miss = []
    for path, old, new, count in w["edits"]:
        p = os.path.join(tmp, path)
        s = open(p, encoding="utf-8").read()
        n = s.count(old)
        if n != count:
            miss.append(f"{path} 的替換目標出現 {n} 次（預期 {count}）")
            continue
        open(p, "w", encoding="utf-8").write(s.replace(old, new))
    print(f"=== {name}（{w['kind']}；情境 {', '.join(w['scen'])}）")
    print(f"    說明：{w['note']}")
    if miss:
        bad += 1
        print("    判定：無法撤回（替換目標不符）→ 不成立")
        for m in miss:
            print("    " + m)
        shutil.rmtree(tmp)
        continue
    env = {k: v for k, v in os.environ.items() if k.lower() not in ("https_proxy", "http_proxy")}
    p = subprocess.run([sys.executable, os.path.join(HERE, "scenarios.py"), tmp] + w["scen"], capture_output=True, text=True, env=env)
    open(os.path.join(LOGDIR, f"{name}.log"), "w", encoding="utf-8").write(p.stdout + p.stderr)
    status = {}
    for ln in p.stdout.split("\n"):
        m = LINE.match(ln)
        if m:
            status[m.group(2)] = (m.group(1), ln)
    summ = [ln for ln in p.stdout.split("\n") if ln.startswith("PASS ") and "／" in ln]
    print(f"    scenarios.py exit {p.returncode}；{summ[-1] if summ else '無摘要'}")
    red_ok = all(status.get(k, ("缺",))[0] == "FAIL" for k in w["red"])
    green_ok = all(status.get(k, ("缺",))[0] == "PASS" for k in w["green"])
    print("    自身斷言（必須 FAIL）：")
    for k in w["red"]:
        print(f"      {status[k][1] if k in status else '缺  [' + k + ']（沒有執行到）'}")
    if w["green"]:
        print("    另一層防線（必須仍 PASS）：")
        for k in w["green"]:
            print(f"      {status[k][1] if k in status else '缺  [' + k + ']（沒有執行到）'}")
    side = [v[1] for k, v in status.items() if v[0] == "FAIL" and k not in w["red"]]
    print(f"    連帶失敗（不算這條撤回的證明）：{len(side)} 條")
    for ln in side:
        print(f"      {ln}")
    verdict = red_ok and green_ok
    print(f"    判定：{'成立（紅在自身斷言，另一層仍綠）' if verdict else '不成立'}"
          + ("" if red_ok else "；有自身斷言沒有轉紅") + ("" if green_ok else "；有應仍綠的斷言轉紅"))
    bad += 0 if verdict else 1
    shutil.rmtree(tmp)
print(f"\n===== 撤回摘要：{len([w for w in W_LIST if not ONLY or w['name'] in ONLY])} 條，不成立 {bad} 條 =====")
sys.exit(1 if bad else 0)
