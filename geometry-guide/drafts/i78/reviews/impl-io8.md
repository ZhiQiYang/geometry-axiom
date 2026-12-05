# I78 草稿第八版：實作報告（決策包第 13 題）

- base SHA：`991c76b2cdeccf0b0f53da7e7d4cf3043ad98311`（`refs/pull/549/head`）。條文基準 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，`公理層.md` LF 版 SHA-256 `480708e9b2547b31…`。今日 `git ls-remote` 兩者都沒動。
- 分支：無。任務說不推分支；只在 scratchpad 改草稿與候選檔。
- head SHA：無新 commit。測試在 detach 於 base 的 sparse worktree `fixio/io8/wt8-fixio8` 上跑（已刪）。
- 產物：
  - 草稿 `io-clause-draft.md`：504 行，SHA-256 `a97d9ed0642527c978cbffd125f2c2cad89b0e2902893476729ba293cae10de6`。
  - 修正紀錄 `fix-io8.md`。
  - 候選補丁 `fixio/candidate-tests/all-candidates.patch`：SHA-256 `1a241f9023fea8497d765de62e464f1c3485796fafa5ab528e86bc413cc443f2`。
  - T3 `fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`：SHA-256 `9a54c46a…c906ef`。
  - 備份都在 `fixio/io8/`（`*.v7b.*`）。
- 沒碰 `公理層.md`；沒推、沒開 PR、沒留言；沒改 `tests/` 頂層 `*.py`。主工作樹 `git status --short` 0 行。

## 逐項對照（全屬決策包第 13 題「IO 片：擬條文給你核」，`decisions.md:20`）

| 項 | 來源 | 改了什麼 | 依據 |
|---|---|---|---|
| 0 | `verify-io7-code.md` B1 | 沒改，只獨立核對 `fix-io7.md` 末節的修正：head 8 OK；修前紅（含 `109.0 … : I78L_SHARED_DEADLINE`）；兩個撤回各只紅該項；補丁 `a89d2d48…` 乾淨套到 `991c76b2c` | (l)「各步共用，不重新起算」 |
| 1 | 條文鏡頭非阻擋 4 | 條文 (l) 末句拿掉「，兩者依既有條文」（唯一的條文區塊改動，逐字 diff 在 `fix-io8.md` 第 1 節）；「刻意不寫」加說明（`:269`） | 既有條文沒有專門規定驗證清理或逾時的狀態與碼；I33:1607-1609 只管容量與精度；`scenario_verify.py:63-64` 的 `I32` 是實作 |
| 2 | 條文鏡頭非阻擋 2 | 第八節步驟 1：部分核可時物理理由同步刪改，並列入要核可的 diff（`:473`、`:475`） | `AGENTS.md`「條文是驗收基準」：逐條 diff 給使用者看過 |
| 3 | 條文鏡頭非阻擋 3、程式鏡頭 N2 | 第七節：1 MiB 留 I33 附依據與「不必等檢討」的理由（`:456`、`:459`）；可能屬 I33 的步驟補寫出與關檔的 ENOSPC（`:458`） | I33:1607「容量與輸出精度不足時回報能力／容量錯誤」、I33:1608「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED」；`model_base.c:504`、`:516-517` |
| 4 | 程式鏡頭 N1 | `:312` 加 `T3_TIMEOUT_PATH_CONTROL` 例外 | — |
| 5 | 條文鏡頭非阻擋 5 | T3 路徑對照拆成獨立測試 `test_timeout_path_control`，與終止次數那項共用 `timed_out_run()`；補丁重產；草稿 `:423`、`:440`、`:445`、`:449-451` 同步 | (l) 不規定碼；I78 的斷言不得因碼值變紅 |
| 6 | 條文鏡頭非阻擋 6、7 | `fix-io7.md:18`、`:21` 加括號更正；草稿 `:267`、`:418` 引用改 `:148-197` | `test_scenario_cleanup_contract.py:193-197` 是 `finally` |

- 第 1 項只改 (l)，(a) 的同一句沒改。理由：(a) 的容量類失敗直接落在 I33，句子指向的條文存在。詳見 `fix-io8.md` 第 1 節。
- 本次沒有新增產品行為、可見文字、UI 入口，不涉及 BACKLOG。

## 先紅後綠原始輸出摘錄（`fixio/io8/logs/`）

項 0（第七版驗證後 T3，head＋候選）：
```
head-T3v7b exit=0 :: Ran 8 tests in 1.832s  OK
m-pre-T3v7b:  AssertionError: 109.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE   FAILED (failures=7)
m-join-T3v7b: AssertionError: 108.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE   FAILED (failures=1)
m-wait-T3v7b: AssertionError: 106.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE   FAILED (failures=1)
```

項 5（逾時碼換掉，條文不規定這個碼）：
```
第七版驗證後  m-codeswap-T3v7b:
FAIL: test_owned_group_is_terminated_at_most_once
AssertionError: 'SCENARIO_NATIVE_TIMEOUT' != 'SCENARIO_NATIVE_DEADLINE' … : T3_TIMEOUT_PATH_CONTROL
FAILED (failures=1)
第八版        m-codeswap-T3v8:
FAIL: test_timeout_path_control
AssertionError: 'SCENARIO_NATIVE_TIMEOUT' != 'SCENARIO_NATIVE_DEADLINE' … : T3_TIMEOUT_PATH_CONTROL
FAILED (failures=1)
```
- 第七版驗證後：I78 的測試方法紅，`I78L_SINGLE_TERMINATE` 沒跑到（假紅）。
- 第八版：只有路徑對照紅，`test_owned_group_is_terminated_at_most_once` 綠。

第八版 T3 其餘：
```
head-T3v8 exit=0 :: Ran 9 tests in 2.162s  OK        （rep1..3 同樣 9 OK）
m-pre-T3v8:  FAILED (failures=7)  含 1 != 2 : I78L_SINGLE_TERMINATE、109.0 … : I78L_SHARED_DEADLINE
m-once-T3v8: AssertionError: 1 != 2 : I78L_SINGLE_TERMINATE                    FAILED (failures=1)
m-join-T3v8: AssertionError: 108.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE   FAILED (failures=1)
m-wait-T3v8: AssertionError: 106.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE   FAILED (failures=1)
```

## 撤回結果

- 把 T3 換回第七版驗證後的檔（撤回拆分），逾時碼換掉時 I78 那個測試方法又紅（`m-codeswap-T3v7b.txt`）。
- 刪 `stop_sent` 檢查（`:301-302`）時，拆開後的 `I78L_SINGLE_TERMINATE` 仍單獨變紅（`m-once-T3v8.txt`）。拆分沒有讓它失守。
- 補丁：
  - 放回舊 T3 重產，與 `a89d2d48…` 逐位元相同（`fixio/io8/regen-v7b.patch`）。
  - 新補丁去掉 `index` 行後只有 T3 段不同。
  - 臨時 index `git apply --cached --check` 通過，實套後 blob 相同。

## 跑過的既有 suite

- head＋第八版候選：`tests.test_scenario_cleanup_contract`、`tests.test_scenario_verify`、`tests.integration.test_scenario_cleanup_observation`，`Ran 49 tests in 156.013s … OK`（`suite-py.txt`）。
- 全在 `unshare -Urm` 內跑，`/tmp/geometry-tests` 綁私有目錄，`/dev/full` 綁 `/dev/null`。結束後主機的 `/dev/full` 仍是 `1,7`。
- `check_refs.py`：`refs 281 flagged 2`。被標的 2 處同前版，是非 ASCII 檔名，已人工核對。

## 需要維護方

- 同前版：新 Python 候選檔要另寫 `tests/suites.d/py__*.json` 才會被 runner 收進來；`run_all.py` 在 head 停在既有錯誤，無法驗證登錄。
- 落地第八節步驟 5 的突變與架構證據重跑，要派 GitHub workflow。

## 未查證

- (a) 的非資源類失敗有沒有專門的既有條文。
- T1、T2、T4 本版沒有重跑（補丁段逐行相同，沒有 native 重建）。
- Windows 行為；第八節步驟 4、5 的落地演練。
