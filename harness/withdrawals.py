#!/usr/bin/env python3
"""具名撤回：把某一道防線從原文拿掉（複製一份 root 再改），跑對應情境。

用法：withdrawals.py <root> [--logdir DIR] [撤回名…]

每條撤回宣告：
- red：這條撤回要驗的斷言代號（必須全部 FAIL，才算「紅在自己要驗的斷言」＝證明成立）。
- green：撤回後仍必須 PASS 的斷言（另一層防線；轉紅就是發現，照實列出）。
- 其他 FAIL 一律列為「連帶失敗」，不算這條撤回的證明。
- kind：單撤（只拿掉一道防線）或組合（同時拿掉兩層，只證明兩層都拿掉的後果，不是另一個獨立漏洞）。
- cls：結果分類（權限真紅／結果分類真紅／可用性退化／輸出契約缺失、備援仍生效／組合撤回）。
每條依序跑 baseline（未撤回，須全綠）→ 撤回（red 全 FAIL、green 全 PASS）→ restore（寫回原文、digest 相同，須全綠）；
三次的 stdout／stderr 各存 <logdir>/<名稱>.<baseline|withdrawn|restore>.<stdout|stderr>。
只有逐項斷言 FAIL 算紅：逾時、行程中途結束、<情境>.ERROR、摘要與逐項不一致都判「不成立」。
每個替換目標的出現次數都先核對（不符就整條判失敗，不跑）。驅動器的 exit：每條都成立才是 0，否則 1。
"""
import hashlib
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
A = ".github/scripts/openai_agent.py"
R = ".github/workflows/openai-adversarial-review.yml"

WREF_CLAUSE = """      ((github.event_name == 'workflow_dispatch' &&
        github.workflow_ref == format('{0}/.github/workflows/openai-worker.yml@refs/heads/main', github.repository)) ||
       ((github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') &&
        github.workflow_ref == format('{0}/.github/workflows/openai-dispatch.yml@refs/heads/main', github.repository)))"""
CREDIT_HALT = (D, "        if event != \"workflow_dispatch\" or args.slot > 1:", "        if False:", 1)
END_REASON_OUT = (W, "          [[ \"$reason\" =~ ^[a-z_]{1,40}$ ]] || reason=\"\"\n", "          reason=\"\"\n", 1)
YAML_STOP = [(DY, f" &&\n      needs.run{n}.outputs.end_reason != 'credit_balance_exhausted'", "", 1) for n in range(1, 6)]

W_LIST = [
    dict(name="DISPATCH_OWNER_TASK_CHECK_REMOVED", cls="權限真紅（派工層；worker 層備援仍生效）", kind="單撤", scen=["non-owner"],
         edits=[(D, "            if is_owner(user):\n                tasks.append(c)", "            if True:\n                tasks.append(c)", 1)],
         red=["nonowner.task-not-claimed"], green=["nonowner.batch-requests", "nonowner.prepare-rejects"],
         note="派工層錯認領非擁有者任務；worker prepare 仍拒，本批沒有為它啟動模型（green 驗這點）。不證明非擁有者能啟動模型。"),
    dict(name="DISPATCH_RESULT_AUTHOR_CHECK_REMOVED", cls="結果分類真紅（假結果被採信 → 擁有者任務被略過）", kind="單撤", scen=["non-owner"],
         edits=[(D, "if m and (is_bot(user) or is_owner(user)):", "if m:", 1)],
         red=["nonowner.fake-result-ignored"], green=["nonowner.fake-marker-ignored", "nonowner.task-not-claimed"],
         note="只撤結果留言的作者檢查：非擁有者假結果使擁有者任務 T5 被當成已處理。"),
    dict(name="DISPATCH_MARKER_AUTHOR_CHECK_REMOVED", cls="結果分類真紅（假標記被採信 → 擁有者任務被略過）", kind="單撤", scen=["non-owner"],
         edits=[(D, "if m and is_bot(user):\n            handled", "if m:\n            handled", 1)],
         red=["nonowner.fake-marker-ignored"], green=["nonowner.fake-result-ignored", "nonowner.task-not-claimed"],
         note="只撤派工標記的作者檢查：非擁有者假標記使擁有者任務 T6 被當成已派。"),
    dict(name="DISPATCH_CAP30_REMOVED", cls="權限真紅（派工層；worker prepare 備援仍生效）", kind="單撤", scen=["cap"],
         edits=[(D, "not (0 < float(cap) <= 30)", "not (0 < float(cap))", 1)],
         red=["cap.refused-marks", "cap.refused-text"], green=["cap.batch-requests", "cap.prepare-rejects"],
         note="派工層把 US$45 交給 worker；worker prepare 仍拒，本批只有合法 T9 的 1 個請求（green）。不是實際以 US$45 執行。"),
    dict(name="DISPATCH_HANDLED_REMOVED", cls="結果分類真紅（已處理的任務被重派）", kind="單撤", scen=["all-done"],
         edits=[(D, "        if cid in handled:\n            continue\n", "", 1)],
         red=["alldone.no-pending", "alldone.no-comments", "alldone.no-worker"], green=[],
         note="串行去重（派工層）。R1-1 的交錯由 WORKER_PREPARE_PRIOR_RESULT_CHECK_REMOVED 與情境 race 另驗。"),
    dict(name="DISPATCH_CREDIT_HALT_REMOVED", cls="結果分類真紅（跨批停止失效；同批 YAML 備援仍生效）", kind="單撤", scen=["credit"], edits=[CREDIT_HALT],
         red=["credit.next-schedule-halt"], green=["credit.yaml-stop", "credit.no-more-tasks", "credit.one-request"],
         note="跨批停止層：同批仍由 YAML 擋住（green），下一批 schedule 才又派出。"),
    dict(name="WORKER_END_REASON_OUTPUT_REMOVED", cls="輸出契約缺失，備援仍生效（單撤不造成後續請求）", kind="單撤", scen=["credit"], edits=[END_REASON_OUT],
         red=["credit.output-contract", "credit.yaml-stop"],
         green=["credit.claim2-no-go", "credit.no-more-tasks", "credit.one-request", "credit.next-schedule-halt"],
         note="只刪 worker 的 end_reason output。output／YAML 編排契約紅；同批 claim2 讀到可信結果留言回 go=false（green），"
              "本批仍只 1 個請求。分類：輸出契約缺失、備援仍生效；不得稱單撤造成後續請求（多次請求只在下面兩條組合撤回出現）。"),
    dict(name="DISPATCH_CREDIT_HALT_AND_YAML_STOP_REMOVED", cls="組合撤回", kind="組合", scen=["credit"], edits=[CREDIT_HALT] + YAML_STOP,
         red=["credit.yaml-stop", "credit.no-more-tasks", "credit.one-request", "credit.next-schedule-halt"], green=["credit.output-contract"],
         note="同時拿掉 claim 層與 YAML 層；只證明兩層都拿掉的後果。"),
    dict(name="WORKER_END_REASON_OUTPUT_AND_DISPATCH_CREDIT_HALT_REMOVED", cls="組合撤回", kind="組合", scen=["credit"], edits=[END_REASON_OUT, CREDIT_HALT],
         red=["credit.output-contract", "credit.yaml-stop", "credit.no-more-tasks", "credit.one-request"], green=[],
         note="同時拿掉 worker output 與 claim 層；只證明兩層都拿掉的後果，不是另一個獨立漏洞。"),
    dict(name="WORKER_WORKFLOW_REF_CHECK_REMOVED", cls="權限真紅（只在 evil.yml 入口）", kind="單撤", scen=["triggers"],
         edits=[(W, WREF_CLAUSE, "      (github.event_name == 'workflow_dispatch' || github.event_name == 'schedule')", 4)],
         red=["triggers.evil-caller"], green=["triggers.issue-comment-caller", "triggers.manual-ok", "triggers.tmp-branch"],
         note="只有 main 上其他 workflow 的 workflow_call 入口被打開；issue_comment 與暫時分支仍由事件／ref 條件擋住（green）。"),
    dict(name="WORKER_OWNER_IF_LEFT_AS_DISPATCH_ONLY", cls="可用性退化（不是安全繞過）", kind="單撤", scen=["pending"],
         edits=[(W, WREF_CLAUSE, "      github.event_name == 'workflow_dispatch'", 4)],
         red=["pending.results"], green=["pending.marks", "pending.handled-skip"],
         note="可用性回歸：schedule 認領後 worker 四個 job skipped、沒有結果。不是安全繞過。"),
    dict(name="WORKER_BRANCH_SUFFIX_REMOVED", cls="可用性退化（分支名衝突；真遠端 push 未覆蓋）", kind="單撤", scen=["pending"],
         edits=[(W, "${{ contains(github.workflow_ref, '/.github/workflows/openai-dispatch.yml@') && format('openaiworker/{0}-{1}', github.run_id, inputs.task_comment_id) || format('openaiworker/{0}', github.run_id) }}",
                 "openaiworker/${{ github.run_id }}", 1)],
         red=["pending.branch-unique"], green=["pending.results"],
         note="同一派工 run 的兩件分支名相同。重演的 push 是模擬（假模型不 commit），沒有重現真遠端 push 衝突。"),
    dict(name="WORKER_ARTIFACT_SUFFIX_REMOVED", cls="可用性退化（artifact 同名衝突）", kind="單撤", scen=["artifact", "pending"],
         edits=[(W, "openai-worker-task-${{ steps.task.outputs.comment_id }}", "openai-worker-task", 1),
                (W, "openai-worker-task-${{ needs.prepare.outputs.comment_id }}", "openai-worker-task", 2),
                (W, "openai-worker-output-${{ needs.prepare.outputs.comment_id }}", "openai-worker-output", 4)],
         red=["art.second-upload-ok", "art.second-runs"], green=["art.precondition-delete-failed", "pending.results", "pending.artifacts-deleted"],
         note="刪除正常時名稱可重用，尾碼看不出作用（pending 仍綠）；第 1 件刪除失敗時第 2 件同名上傳衝突、沒有執行。"
              "artifact 服務是模擬（同名即失敗，依 upload-artifact v4 文件），未在真 GitHub 驗。"),
    dict(name="WORKER_PREPARE_PRIOR_RESULT_CHECK_REMOVED", cls="結果分類真紅（重複派工啟動模型）", kind="單撤", scen=["race"],
         edits=[(W, "if prior and not rerun:", "if False:", 1)],
         red=["race.prepare-rejects", "race.no-request", "race.late-manual-rejected", "race.late-manual-no-request"],
         green=["race.precondition-stale-claim", "race.rerun-allowed"],
         note="R1-1 修正（e967b1a5 的 prepare 入場重讀結果）。concurrency 群組的真排隊行為本機未驗。"),
    dict(name="WORKER_PREPARE_PRIOR_RESULT_AUTHOR_CHECK_REMOVED", cls="結果分類真紅（假結果擋掉擁有者任務）", kind="單撤", scen=["non-owner"],
         edits=[(W, "(bot or is_owner(u))", "True", 1)],
         red=["nonowner.t5-executed"], green=["nonowner.fake-result-ignored", "nonowner.task-not-claimed"],
         note="R1-1 修正的作者條件：拿掉後非擁有者假結果能讓 prepare 擋掉擁有者任務 T5（派工層仍照派，green）。"),
    dict(name="AGENT_BUDGET_AT_CAP_GE_REVERTED", cls="結果分類真紅（恰等上限被判 completed／工具被執行）", kind="單撤", scen=["budget-cap"],
         edits=[(A, "            if self.cost >= self.a.max_budget_usd:\n                # 本輪", "            if self.cost > self.a.max_budget_usd:\n                # 本輪", 1)],
         red=["budget.equal-final", "budget.equal-tool"], green=["budget.below-final", "budget.over-tool"],
         note="dd90780b 的 R1-2 修正（usage 入帳後 >= 上限）改回 e967b1a5 的 >。恰等上限的兩例紅；上限以下與大於上限兩例仍綠。"),
    dict(name="REVIEW_FORMATTER_TRUNCATE_BEFORE_SCRUB", cls="結果分類真紅（公開留言露出憑證前綴殘段；合成假字串）", kind="單撤",
         scen=["formatter-boundary"],
         edits=[(R, 'msg = SECRET.sub("[疑似憑證已遮蔽]", str(err.get("message") or "")).replace("\\n", " ")[:300]',
                 'msg = SECRET.sub("[疑似憑證已遮蔽]", str(err.get("message") or "")[:300].replace("\\n", " "))', 1)],
         red=["fmt.review-boundary"], green=["fmt.review-short-key", "fmt.review-result-key", "fmt.worker-boundary"],
         note="審查留言產生器改回 e967b1a5 的「先截短再遮蔽」（仍有遮蔽，只換順序）。跨 300 字元邊界的假金鑰留下 sk-proj-XXXX 殘段；"
              "短訊息的完整假金鑰仍被遮蔽（green）。合成字串，不代表真金鑰外洩。"),
    dict(name="WORKER_FORMATTER_TRUNCATE_BEFORE_SCRUB", cls="結果分類真紅（公開留言露出憑證前綴殘段；合成假字串）", kind="單撤",
         scen=["formatter-boundary"],
         edits=[(W, 'msg = SECRET.sub("[疑似憑證已遮蔽]", str(err.get("message") or "")).replace("\\n", " ")[:300]',
                 'msg = SECRET.sub("[疑似憑證已遮蔽]", str(err.get("message") or "")[:300].replace("\\n", " "))', 1)],
         red=["fmt.worker-boundary"], green=["fmt.worker-short-key", "fmt.worker-result-key", "fmt.review-boundary"],
         note="worker 結果留言產生器只把順序改成先截短再遮蔽（e967b1a5 這裡完全沒有遮蔽，此撤回比回到 e967b1a5 更窄）。"),
]

LINE = re.compile(r"^(PASS|FAIL)  \[([^\]]+)\] (.*)$")
SUMMARY = re.compile(r"^PASS (\d+)／(\d+)；FAIL (\d+)$")
TIMEOUT = 900
os.makedirs(LOGDIR, exist_ok=True)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_scen(root, scen, tag, name):
    """跑一次 scenarios.py；stdout／stderr 分開存檔。回傳 (exit, {代號: (PASS|FAIL, 行)}, 摘要行, 異常說明)。
    異常＝逾時、沒有摘要行（行程中途死掉）、或出現 <情境>.ERROR：這些不是斷言失敗，不得當成撤回的紅。"""
    env = {k: v for k, v in os.environ.items() if k.lower() not in ("https_proxy", "http_proxy")}
    try:
        p = subprocess.run([sys.executable, os.path.join(HERE, "scenarios.py"), root] + scen,
                           capture_output=True, text=True, env=env, timeout=TIMEOUT)
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = "timeout", (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), \
            (e.stderr or b"").decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
    for ext, data in (("stdout", out), ("stderr", err)):
        open(os.path.join(LOGDIR, f"{name}.{tag}.{ext}"), "w", encoding="utf-8").write(data)
    status = {}
    for ln in out.split("\n"):
        m = LINE.match(ln)
        if m:
            status[m.group(2)] = (m.group(1), ln)
    summ = [ln for ln in out.split("\n") if SUMMARY.match(ln)]
    anomaly = []
    if rc == "timeout":
        anomaly.append(f"逾時 {TIMEOUT} 秒")
    if not summ:
        anomaly.append("沒有摘要行（行程中途結束）")
    anomaly += [f"情境出錯 {k}" for k in status if k.endswith(".ERROR")]
    if summ and rc not in ("timeout",):
        m = SUMMARY.match(summ[-1])
        fails = sum(v[0] == "FAIL" for v in status.values())
        if int(m.group(3)) != fails or (rc == 0) != (fails == 0):
            anomaly.append(f"摘要／結束碼與逐項不一致（exit {rc}、摘要 {summ[-1]}、逐項 FAIL {fails}）")
    return rc, status, (summ[-1] if summ else "無摘要"), anomaly


def digests(root, paths):
    return {pth: sha(os.path.join(root, pth)) for pth in sorted(paths)}


bad = 0
for w in W_LIST:
    name = w["name"]
    if ONLY and name not in ONLY:
        continue
    print(f"=== {name}（{w['kind']}；分類：{w['cls']}；情境 {', '.join(w['scen'])}）")
    print(f"    說明：{w['note']}")
    tmp = tempfile.mkdtemp(prefix="wd-", dir=TMP_ROOT)
    shutil.copytree(os.path.join(ROOT, ".github"), os.path.join(tmp, ".github"))
    touched = {e[0] for e in w["edits"]}
    orig = digests(ROOT, touched)
    # baseline：未撤回的同一份複本，所有斷言都必須 PASS。
    b_rc, b_st, b_sum, b_an = run_scen(tmp, w["scen"], "baseline", name)
    b_ok = b_rc == 0 and not b_an and all(v[0] == "PASS" for v in b_st.values())
    print(f"    baseline（未撤回）：scenarios.py exit {b_rc}；{b_sum}" + (f"；異常：{'；'.join(b_an)}" if b_an else ""))
    saved = {pth: open(os.path.join(tmp, pth), encoding="utf-8").read() for pth in touched}
    miss = []
    for path, old, new, count in w["edits"]:
        pp = os.path.join(tmp, path)
        text = open(pp, encoding="utf-8").read()
        n = text.count(old)
        if n != count:
            miss.append(f"{path} 的替換目標出現 {n} 次（預期 {count}）")
            continue
        open(pp, "w", encoding="utf-8").write(text.replace(old, new))
    if miss:
        bad += 1
        print("    判定：無法撤回（替換目標不符）→ 不成立")
        for m in miss:
            print("    " + m)
        shutil.rmtree(tmp)
        continue
    after = digests(tmp, touched)
    for pth in sorted(touched):
        print(f"    撤回檔 {pth}：原 sha256 {orig[pth]} → 撤回後 {after[pth]}")
    rc, status, summ, an = run_scen(tmp, w["scen"], "withdrawn", name)
    print(f"    撤回後：scenarios.py exit {rc}；{summ}" + (f"；異常：{'；'.join(an)}" if an else ""))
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
    # restore：寫回原文、核對 digest 與原檔相同，再跑一次，必須全綠。
    for pth, text in saved.items():
        open(os.path.join(tmp, pth), "w", encoding="utf-8").write(text)
    back = digests(tmp, touched)
    r_rc, r_st, r_sum, r_an = run_scen(tmp, w["scen"], "restore", name)
    r_ok = back == orig and r_rc == 0 and not r_an and all(v[0] == "PASS" for v in r_st.values())
    print(f"    restore（寫回原文，digest {'與原檔相同' if back == orig else '與原檔不同'}）：scenarios.py exit {r_rc}；{r_sum}"
          + (f"；異常：{'；'.join(r_an)}" if r_an else ""))
    verdict = b_ok and red_ok and green_ok and not an and rc == 1 and r_ok
    why = []
    if not b_ok:
        why.append("baseline 不是全綠")
    if not red_ok:
        why.append("有自身斷言沒有轉紅")
    if not green_ok:
        why.append("有應仍綠的斷言轉紅")
    if an or rc != 1:
        why.append("撤回後的執行有異常（逾時／中途結束／情境出錯），紅不算斷言失敗")
    if not r_ok:
        why.append("restore 不是全綠")
    print(f"    判定：{'成立（baseline 全綠 → 紅在自身斷言、另一層仍綠 → restore 全綠）' if verdict else '不成立：' + '；'.join(why)}")
    bad += 0 if verdict else 1
    shutil.rmtree(tmp)
n_all = len([w for w in W_LIST if not ONLY or w["name"] in ONLY])
print(f"\n===== 撤回摘要：{n_all} 條，成立 {n_all - bad} 條，不成立 {bad} 條 =====")
sys.exit(1 if bad else 0)
