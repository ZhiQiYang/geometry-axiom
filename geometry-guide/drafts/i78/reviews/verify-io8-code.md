# 驗證：I78 條文草稿第八版（程式鏡頭，vcode-io8）

- 對象：`fix-io8.md`、`io-clause-draft.md`（504 行，SHA-256 `a97d9ed0…ae10de6`）、`fixio/candidate-tests/all-candidates.patch`（`1a241f90…c443f2`）。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`。
- 環境：sparse worktree `vcode-io8-wt`，detach 在 `991c76b2c` 並套第八版補丁。測試在 `unshare -Urm` 內跑，`/tmp/geometry-tests` 綁 `vcode-io8-priv`。腳本 `vcode-io8-ns.sh`，突變 `vcode-io8-mut.py`。log 在 `vcode-io8-logs/`。
- 沒推、沒改任何分支、沒留言。做完已刪 worktree 與私有目錄。主工作樹 `git status --short` 0 行。`/dev/full` 仍是 `1,7`。

## 結論

- 阻擋：無。
- 第八版只改了 T3 一個檔。條文區塊只改 (l) 末句。其他改動都在說明、落地步驟與測試紀錄裡。

## 1　B1（第七版驗證後的修正）獨立核對

- 臨時 index `read-tree 991c76b2c`：`a89d2d48…` 補丁 `git apply --cached --check` 通過（`V7B_APPLY_OK`）。第八版補丁也通過（`V8_APPLY_OK`）。
- 第七版驗證後的 T3 在 head：`Ran 8 tests … OK`（`v7b-head.txt`）。
- 我自己的撤回：用 sed 把 `:357`、`:361` 兩處改回 `join(timeout=1)`。結果只紅 `108.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE`（`v7b-join.txt`）。
- 結論：B1 的修正成立，與 `fix-io8.md` 第 0 節相符。

## 2　第八版 T3：base 紅、head 綠

| 情形 | 結果 | log |
|---|---|---|
| head＋第八版補丁 | `Ran 9 tests … OK`。另連跑 5 次全 OK | `head.txt`、`rep1..5.txt` |
| 換成 `991c76b2c^` 的 `scenario_verify.py` | `FAILED (failures=7)`，含 `109.0 … : I78L_SHARED_DEADLINE`、`1 != 2 : I78L_SINGLE_TERMINATE`、`'PASS' == 'PASS' : I78L_WRITER_UNFINISHED_NOT_PASS`。`test_timeout_path_control`、`test_control_passes` 綠 | `base.txt` |

- 7 項紅與實作者的 `m-pre-T3v8.txt` 逐項相同。

## 3　拆開路徑對照（第 5 項）

| 突變 | 第七版驗證後 T3 | 第八版 T3 | log |
|---|---|---|---|
| `:382` 逾時碼換成 `SCENARIO_NATIVE_XTIME`（我自己挑的名字，不是實作者的 `_DEADLINE`） | 紅在 `test_owned_group_is_terminated_at_most_once`，訊息 `: T3_TIMEOUT_PATH_CONTROL`（假紅） | 只有 `test_timeout_path_control` 紅 | `swap-v7b.txt`、`swap-v8.txt` |
| 碼換掉，**同時**刪 `:301-302` 的 `stop_sent` 檢查 | — | 兩項都紅：`1 != 2 : I78L_SINGLE_TERMINATE`，再加路徑對照 | `swap-once-v8.txt` |
| `:378` 清理失敗碼換掉、狀態改 INVALID | — | 9 OK | `swap378-v8.txt` |

- 第二列證明拆開後不會遮住 `I78L_SINGLE_TERMINATE`：路徑對照紅的時候，它照樣會紅。
- 第三列證明第八版 T3 仍然不驗清理失敗的碼與狀態。草稿 `:440` 的反向對照用的是第七版驗證後的 log，第八版的結論也相同。
- 補丁差異：去掉 `index` 行後逐行比，只有 T3 段不同（hunk `+1,193` → `+1,202`、文件字串、`timed_out_run`、新測試）。套用後 5 個整合檔與候選目錄 `cmp` 都相同。

## 4　我自己挑的撤回（實作者沒做的）

這些突變都在第八版 T3 上跑，每個只紅對應的那一項：

| 撤回 | 紅的項目 | log |
|---|---|---|
| 刪 `:245-246` 帶頭者身分核對 | `test_reused_leader_identity_is_never_signalled`：`[] != [(…, SIGKILL)]` | `m-leader.txt` |
| 群組掃描的 `except OSError` 改成 `pass` | `I78L_SCAN_FAILURE_NOT_PASS` | `m-scanok.txt` |
| `:377` 只看讀取執行緒 | `I78L_WRITER_UNFINISHED_NOT_PASS` | `m-writer.txt` |
| 群組屏障期限用完時不設 `cleanup_failed` | `I78L_LIVE_MEMBER_NOT_PASS` | `m-liveok.txt` |
| `remaining()` 每次重給 5 秒 | `I78L_SHARED_DEADLINE` 紅；之後 `test_live_member_after_normal_exit_is_not_a_pass` **卡住不結束**（假時鐘永遠有預算），120 秒後我手動停掉 | `m-fresh.txt` |

- 最後一列是非阻擋 N1。

## 5　受影響的既有 suite

- 第八版只改 `tests/integration/test_scenario_cleanup_observation.py`，產品碼沒動。
- 測同一支 `_run_bounded` 的既有測試是 `tests.test_scenario_cleanup_contract`、`tests.test_scenario_verify`。
- 結果：`tests.test_scenario_cleanup_contract`＋`tests.test_scenario_verify`＋T3，`Ran 49 tests in 97.408s OK`（`suite.txt`），與實作者 `suite-py.txt` 一致。
- 說明：我第一次跑時，同時在同一個 worktree 做突變，所以有 2 個 error，訊息是 `Executable, verifier or axiom changed during verification.`（`suite-contaminated.txt`）。這是我自己造成的，不是回歸。確認 `scenario_verify.py` 已還原、T3 與候選相同之後重跑，結果是綠的。

## 6　tests/ 頂層與證據

- 第八版補丁比第七版驗證後多改的只有 T3，它在 `tests/integration/`。`tests/` 頂層的 `*.py` 沒動。
- `tests/mutation_bridge.py:142-153` 的 `oracle_hash` 只收 `tests/*.py`、`tests/*.c`、`tests/fixtures/**/*.scene`、根目錄 `*.scene`。T3 不在其中，突變證據不會過期。
- 補丁裡的 `tests/test_write_safety.js` 與第七版相同，第八版沒有新影響。
- 成本：每次多跑一個 0.3 秒逾時的子程序，T3 總時間約 2.1 秒。

## 7　草稿改動核對

- 條文區塊（`:212-227`）與 v7b 相比只差 `:225` 末句，與 `fix-io8.md` 列的 diff 逐字一致。其他程式碼區塊沒變。
- (l) 改成「本款不規定失敗的狀態與診斷碼」：
  - 我讀了 main LF 的 I31（`:1583-1589`）、I32（`:1590-1592`）、I33（`:1604-1609`）、I72（`:2065-2073`），也 grep 了「逾時」。
  - 沒有條文專門規定隔離驗證清理失敗或逾時的狀態與碼。I31 只講失敗不可冒充完整。`:269` 的說法成立。
- I33 引用：`:1607` 是「容量與輸出精度不足時回報能力／容量錯誤…」，`:1608` 是「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED…」，都正確。`axiom-main.md` 的 SHA-256 與 `git show 16f64b652:公理層.md | tr -d '\r'` 相同（`480708e9…`）。
- 程式行號在 head 上逐行看過，都正確：
  - `scenario_verify.py`：`:63-64`、`:245-246`、`:301-302`、`:353`、`:357`、`:361`、`:377`、`:378`、`:382`。
  - `model_base.c`：`:497`、`:501`、`:503-505`、`:504`、`:515`、`:516`、`:517`。
  - `test_scenario_cleanup_contract.py`：`:148` 是 def，`:187-192` 是斷言，`:193-197` 是 `finally`，`:199` 是下一個測試。
- 殘留檢查：
  - `grep -cP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0。
  - `SCENARIO_` 只出現在 `H6_SCENARIO_*` 三個測試識別字（3／2／1 次）。
  - 「既有條文」剩 `:14`、`:31`、`:238`、`:265`、`:269`，都講 (a) 或說明 v8 的改法，沒有一處把 (l) 指向既有條文。
- `:312` 的「唯一例外」：我列了補丁中所有斷言名字串。非 `I78` 開頭的，只有 `T3_TIMEOUT_PATH_CONTROL` 與 JS 檔原有的 `H6_FEEDBACK_*`（context 行，不是新增）。`I78_IO_FAULT`、`I78_ATOMIC_HARNESS` 是環境變數，`SHELL_DRAFT` 是情境標籤，都不是斷言名。所以「唯一例外」成立。
- `fix-io7.md` 兩處用括號更正，原句保留，與任務要求相符。

## 非阻擋

- N1：T3 沒有逐測試的時間上限。「`remaining()` 每次重給期限」這種突變會讓 `test_live_member_after_normal_exit_is_not_a_pass` 無限迴圈，不會乾淨地變紅（`m-fresh.txt`）。這是第七版以前就有的，不是第八版引入。T3 若登錄進 suites.d，runner 的 `timeout`（既有例 1200 秒）會兜底，但訊息是逾時，不是斷言。可考慮給假時鐘的替身加步數上限。
- N2：拆開之後，`I78L_SINGLE_TERMINATE` 所在那一次執行，本身不再證明走過逾時分支。這要靠 `test_timeout_path_control` 對同一個確定性情境另跑一次來證明。兩次設定相同（`timed_out_run`），目前可接受；草稿 `:445` 也寫了兩者共用。
- N3（既有，草稿 `:434` 已揭露）：新的 Python 候選檔都沒有 `tests/suites.d/py__*.json`，CI 不會收進來。需要維護方。
- N4：草稿 `:31` 說 (a) 不改的理由「見 `fix-io8.md`」，把理由放在草稿之外。核可者只讀草稿時看不到；可把一句理由搬進 `:269` 附近。

## 未查證

- T1、T2、T4 沒有重跑：補丁中它們的段逐行相同，也沒有 native 重建。
- Windows 行為。
