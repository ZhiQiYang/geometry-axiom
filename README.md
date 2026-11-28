# openai-dispatch 本機重演證據（PR #465）

目前這批對應 PR head `e967b1a5a90f78070a72173a5cc8deb74ab8877f`（main `f9c911cb17028e1fac633f15a0823f839de00ede`）。
修正 ChatGPT 審查 7241002194「須改」第 3 點與「記錄」第 5 節指出的 manifest 與撤回歸因問題。

## 檔案

- `harness/`：重演器原始碼（只是證據工具，不屬於 PR 的六個產品檔）。
  - `replay.py`：照 YAML 原文求值 job 圖與 if（`ghexpr.py`），真的執行派工 gate／claim step、worker prepare step、
    report 兩個 step、模型 step 的 end_reason 段落、push step 的分支名核對那一行；其他以模擬代替：checkout、
    artifact 服務（同名即失敗）、work job 的隔離與安裝（改為直接以真 openai SDK 3.56.0 跑 `openai_agent.py`，連假
    Responses API）、push 的其他檢查（假模型不 commit，一律「沒有 commit」拒推）；`cleanup-ok`／`bundle-status`
    由重演器直接寫入。每個 shell step 的輸出全部照印（不截尾）。
  - `fakes.py`：假 GitHub REST API（含交錯注入 `hooks` 與 artifact 刪除失敗 `delete_fail`）與假 OpenAI Responses API。
  - `bin/gh`：gh 替身。`gen_dispatch_yml.py`：產生 `openai-dispatch.yml` 的一次性產生器（產物在 PR，產生器不進 PR）。
  - `scenarios.py`：九組情境，每個斷言有固定代號 `[情境.名稱]`。
  - `withdrawals.py`：十五條具名撤回。每條宣告 `red`（必須 FAIL 的自身斷言）與 `green`（必須仍 PASS 的另一層防線）；
    其餘 FAIL 列為「連帶失敗」，不算證明。`kind` 標明單撤或組合。驅動器 exit 0 只在全部撤回成立時。
- `runs/source-<head>.sha256`：被測的六個產品檔的 SHA-256。
- `runs/green-<head>.out`：全部情境。`runs/withdrawals-<head>.out` 與 `runs/withdrawals-<head>/*.log`：全部撤回。
- `runs/red-prev-head-2d21d5a6….out`：同一套情境配前一個 head（R1-1 修正前）先紅。
- 舊批（head `2d21d5a6`，舊 harness）：`runs/green-2d21d5a6….out`、`runs/red-old-worker-c12862c0.out`、
  `runs/withdrawals-2d21d5a6….out`、`runs/withdrawals/*.log`，保留作歷史；其中 `WORKER_WORKFLOW_REF_CHECK_REMOVED`
  受共用請求計數污染、`WORKER_END_REASON_OUTPUT_REMOVED_ALONE` 標成「預期仍綠」的分類有誤，以新批為準。
- `SHA256SUMS`：本目錄所有檔案的 SHA-256，**不含 `SHA256SUMS` 自身**；它自己的雜湊寫在 PR 留言（檔外）。
  核對：`sha256sum -c SHA256SUMS`。

## 執行

```sh
python3 -m venv /path/venv && /path/venv/bin/pip install openai==3.56.0
git archive e967b1a5a90f78070a72173a5cc8deb74ab8877f .github | tar -x -C /path/root   # 需要 PyYAML、jq
(cd /path/root && sha256sum -c "$OLDPWD/runs/source-e967b1a5a90f78070a72173a5cc8deb74ab8877f.sha256")
AGENT_PY=/path/venv/bin/python python3 harness/scenarios.py /path/root
AGENT_PY=/path/venv/bin/python python3 harness/withdrawals.py /path/root --logdir /path/logs
```

`AGENT_PY` 必填（沒設就停）；`REPLAY_TMP` 可改暫存根目錄（預設系統暫存目錄）。不用真金鑰、不連網路
（兩個假服務都在 127.0.0.1）。
