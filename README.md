# openai-dispatch 本機重演證據（PR #465）

**本批所測的產品 head：`dd90780b70898924911d11ee1335451f5af9cd03`**（main `f9c911cb17028e1fac633f15a0823f839de00ede`）。
對應 ChatGPT 審查 7241935151「須改 3」的六條機械完成條件；六個產品檔的 SHA-256 在
`runs/source-dd90780b70898924911d11ee1335451f5af9cd03.sha256`。
舊 head（`e967b1a5`、`2d21d5a6`）的收據只留作歷史，**不代表新 head**（見下方「舊批」）。

## 檔案

- `harness/`：重演器原始碼（只是證據工具，不屬於 PR 的六個產品檔）。
  - `replay.py`：照 YAML 原文求值 job 圖與 if（`ghexpr.py`），真的執行派工 gate／claim step、worker prepare step、
    report 兩個 step、模型 step 的 end_reason 段落、push step 的分支名核對那一行；其他以模擬代替：checkout、
    artifact 服務（同名即失敗）、work job 的隔離與安裝、push 的其他檢查（假模型不 commit，一律「沒有 commit」拒推）；
    `cleanup-ok`／`bundle-status` 由重演器直接寫入。每個 shell step 的輸出全部照印（不截尾）。
  - **`AGENT_PY` 的實際用途**：`replay.py` 開頭讀環境變數 `AGENT_PY`，必須是**裝了 `openai==3.56.0` 的 Python 直譯器
    執行檔**（不是 `openai_agent.py` 的路徑）。它只用在兩處：`replay.py` 的 `job_work`（以
    `$AGENT_PY -I <root>/.github/scripts/openai_agent.py --mode worker …` 取代 work job 的隔離安裝與模型 step），
    以及 `scenarios.py` 的情境 `budget-cap`（同一支直譯器直接跑 `openai_agent.py`）。沒設或不可執行就停止，不猜路徑。
    留言產生器（情境 `formatter-boundary`）與其他 step 用系統的 `python3`。
  - `fakes.py`：假 GitHub REST API（含交錯注入 `hooks` 與 artifact 刪除失敗 `delete_fail`）與假 OpenAI Responses API
    （`script` 可逐請求指定 usage 與 function_call）。
  - `bin/gh`：gh 替身。`gen_dispatch_yml.py`：產生 `openai-dispatch.yml` 的一次性產生器（產物在 PR，產生器不進 PR）。
  - `scenarios.py`：十一組情境，每個斷言有固定代號 `[情境.名稱]`。結束碼由逐項 FAIL 決定（任一 FAIL 就 1；
    情境本身出錯記成 `<情境>.ERROR` 也是 FAIL）。dd90780b 新增的兩組回歸：
    - `budget-cap`：usage 入帳後累計**恰等於**上限（gpt-6.2-astra、input 125000 token ＝ US$1.0000、上限 1）。
      `budget.equal-final`（最終文字）、`budget.equal-tool`（write_file），對照 `budget.below-final`（US$0.992）、
      `budget.over-tool`（US$1.008）。
    - `formatter-boundary`：取兩支 workflow 留言 step 的 heredoc Python 原文，`error.message = "m"*288 + "sk-proj-" + "X"*30`
      （憑證跨 300 字元邊界）。`fmt.review-boundary`、`fmt.worker-boundary`，對照短訊息完整假金鑰與模型報告含假金鑰。
      合成假字串，只驗留言產生器這一道，不代表真金鑰曾外洩。
  - `withdrawals.py`：十八條具名撤回。每條宣告 `red`（必須 FAIL 的自身斷言）、`green`（必須仍 PASS 的另一層防線）、
    `kind`（單撤／組合）與 `cls`（分類，見下）。每條依序跑 **baseline**（同一份複本未撤回，須全綠）→ **撤回**
    → **restore**（寫回原文、核對 digest 與原檔相同，須全綠），並印出被改檔撤回前後的 SHA-256。
    其餘 FAIL 列為「連帶失敗」，不算證明。只有逐項斷言 FAIL 算紅：逾時、行程中途結束、`<情境>.ERROR`、
    摘要與逐項不一致一律判「不成立」。驅動器結束碼：每條都成立才是 0，否則 1。
- `runs/source-<head>.sha256`：被測六個產品檔的 SHA-256。
- `runs/green-<head>.{stdout,stderr,exit}`：全部情境的原始輸出與結束碼。
- `runs/red-prev-head-e967b1a5….{stdout,stderr,exit}`：兩組新回歸配前一個 head `e967b1a5`（修正前）先紅。
- `runs/withdrawals-<head>.{stdout,stderr,exit}`：撤回驅動器的輸出與結束碼；
  `runs/withdrawals-<head>/<撤回名>.<baseline|withdrawn|restore>.<stdout|stderr>`：每條撤回三次執行的原始輸出。
- `runs/clean-checkout-<head>.txt`：在乾淨 clone 照本 README「執行」一節逐字跑的紀錄（命令、結束碼、摘要比對）。
- 舊批（只留作歷史，不代表新 head）：`runs/green-e967b1a5….out`、`runs/withdrawals-e967b1a5….out`、
  `runs/withdrawals-e967b1a5…/*.log`、`runs/source-e967b1a5….sha256`；更舊的 `2d21d5a6` 批：
  `runs/green-2d21d5a6….out`、`runs/red-old-worker-c12862c0.out`、`runs/red-prev-head-2d21d5a6….out`、
  `runs/withdrawals-2d21d5a6….out`、`runs/withdrawals/*.log`（其中 `WORKER_WORKFLOW_REF_CHECK_REMOVED` 受共用請求計數污染、
  `WORKER_END_REASON_OUTPUT_REMOVED_ALONE` 分類有誤）。
- `SHA256SUMS`：本目錄所有檔案的 SHA-256，**不含 `SHA256SUMS` 自身**；它自己的雜湊寫在 PR 留言（檔外）。

## 撤回分類（`cls`）

- **權限真紅**：拿掉一道權限／入口防線，自身斷言紅（例如 `WORKER_WORKFLOW_REF_CHECK_REMOVED` 只在 evil.yml 入口紅）。
- **結果分類真紅**：拿掉後結果被錯判（假結果被採信、恰等上限判 completed、留言露出憑證殘段等）。
- **可用性退化**：拿掉後正常工作做不成或互相衝突，不是安全繞過。
- **輸出契約缺失，備援仍生效**：`WORKER_END_REASON_OUTPUT_REMOVED` 只刪 worker 的 end_reason output；
  YAML 契約斷言紅，但同批 claim2 讀到可信結果留言回 `go=false`、本批仍只 1 個假 API 請求。**不得**稱單撤造成後續請求。
- **組合撤回**：同時拿掉兩層，只證明兩層都拿掉的後果（多次假請求只出現在這裡），不是另一個獨立漏洞。

`WORKER_WORKFLOW_REF_CHECK_REMOVED` 的情境 `triggers` 對每個 worker 變體各用一則新任務留言，並各自量本案例的假 API
請求增量（`本案例請求 N`），不用共用累計數。

## 執行

在本分支的乾淨 checkout 根目錄（含 PR 的 git 物件，例如 `git fetch origin pull/465/head`）執行；需要 PyYAML、jq：

```sh
python3 -m venv /path/venv && /path/venv/bin/pip install openai==3.56.0
git archive dd90780b70898924911d11ee1335451f5af9cd03 .github | tar -x -C /path/root
(cd /path/root && sha256sum -c "$OLDPWD/runs/source-dd90780b70898924911d11ee1335451f5af9cd03.sha256")
AGENT_PY=/path/venv/bin/python python3 harness/scenarios.py /path/root; echo "scenarios exit $?"
AGENT_PY=/path/venv/bin/python python3 harness/withdrawals.py /path/root --logdir /path/logs; echo "withdrawals exit $?"
sha256sum -c SHA256SUMS
```

`/path/root` 須先存在（空目錄）。預期：`scenarios exit 0`、摘要 `PASS 63／63；FAIL 0`；
`withdrawals exit 0`、`撤回摘要：18 條，成立 18 條，不成立 0 條`。
`REPLAY_TMP` 可改暫存根目錄（預設系統暫存目錄）。不用真金鑰、不連網路（兩個假服務都在 127.0.0.1）。

## 沒有覆蓋（未驗）

真 GitHub 的 concurrency 群組排隊、可重用 workflow 的真 actor／triggering_actor／workflow_ref、真 artifact 服務與真遠端 push、
真 SDK usage／service_tier 與實際計費、HTTP 429 的真實回報格式。work job 的隔離（跨 UID、root-owned launcher）以直接執行代替。
