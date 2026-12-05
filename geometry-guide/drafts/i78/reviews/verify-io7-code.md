# 對抗驗證（程式鏡頭）：I78 條文草稿第七版（決策包第 13 題）

- 對象：`io-clause-draft.md`（SHA-256 `a7bc2c234e56a7bb…`，493 行）、`fix-io7.md`、`fixio/candidate-tests/all-candidates.patch`（`e3a9bf0a659941e2…`）。兩個雜湊都與報告相符。
- 基準：今日 `git ls-remote`：main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- 沒推、沒改任何分支、沒留言、沒改草稿或候選。主工作樹 `git status --short` 0 行。
- 環境：sparse worktree `vcode-io7-wt`（detach 在 `991c76b2c`，套候選）；全部測試在 `unshare -Urm` 內跑（`vcode-io7/ns.sh`：`/tmp/geometry-tests` 綁 `vcode-io7/priv`，`/dev/full` 綁 `/dev/null`，先核 `1,3` 才跑）。結束時 `/dev/full` 仍是 `1,7`。worktree 與 `priv` 已刪。
- log：`vcode-io7/logs/`。突變腳本 `vcode-io7/mut.py`。

## 結論

- 候選補丁乾淨套在 `991c76b2c`；套後 5 個整合檔與 scratchpad 候選逐位元相同。v6→v7 補丁只有 T3 的 hunk 不同（`index c2bc74be7` → `df81c430a`，`+1,132` → `+1,141`），`regen-v6.patch` 與 v6 備份 `cmp` 相同。
- T3 先紅後綠可重現；我自選的 5 個撤回都照預期；受影響 suite 全綠；沒有動 `tests/` 頂層 `*.py`。
- 有 1 項 blocking：第五節第 15 列（`io-clause-draft.md:409`）新寫的「這項紅證明的是共用期限」是錯的。我實跑：共用期限的斷言在修前就綠。

## Blocking

### B1　第 15 列「共用 5 秒期限」的修前紅不成立；v7 新寫的說法與實測不符

- 草稿 `io-clause-draft.md:409`：「`H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（斷言等待期限只給一次 5 秒、拋出失敗；另斷言碼值…）｜紅：修前回逾時那個碼，碼值斷言失敗（修前也是失敗；這項紅證明的是共用期限與碼的優先順序，不是「判失敗」）」。`fix-io7.md` 也這樣寫。
- 測試本體 `tests/test_scenario_cleanup_contract.py:187-192`：第一個斷言是碼值（`:187`）。修前碼值不符，後面的斷言根本沒跑。所以修前紅只證明碼的優先順序。v7 已把這點移出條文。
- 我在 `991c76b2c^` 的 `scenario_verify.py` 上跑同一個測試的副本（只改 `parents[2]`），逐步拿掉非條文斷言：
  - 拿掉 `:187` 碼值：紅在 `:188` 訊息 `'cleanup' not found in 'Isolated verification exceeded its execution budget.'`。訊息也是實作細節。
  - 再拿掉 `:188`：紅在 `:190` `0 != 1`（`len(probes)`）。這是「確認範圍擴及群組」，屬上一列，不是共用期限。
  - 再拿掉 `:190`，只留 `cleanup_waits == [5.0]`、`clock <= 105`：修前 `OK`，印出 `cleanup_waits [5] probes 0 now 104.0 code SCENARIO_NATIVE_TIMEOUT`；head 也 `OK`（`logs/pre-deadline-only.txt`、`head-deadline-only.txt`）。
  - 原因：修前 `_run_bounded` 的 `finally` 用 `process.wait(timeout=5)` 加各執行緒 `join(timeout=1)`，各步各自計時；測試的替身只記第一次等待（5），時鐘只推 4 秒，看不出後面幾步有沒有另給期限。
- 反過來，head 上的守門是有的：我加突變 MY9（群組屏障前把 `cleanup_deadline` 重設為 `now + 5`），既有測試紅 `5 != 1 : H6_SCENARIO_CLEANUP_SHARED_DEADLINE`；拿掉碼值與訊息斷言的副本也紅（`logs/MY9-contract.txt`、`MY9-nocode.txt`）。T3 對 MY9 全綠（`MY9-T3.txt`）。
- 影響：條文 (l)「清理期限…各步共用，不重新起算」在 v7 之後沒有條文層級的修前紅。草稿把這點寫成已證明，違反 `AGENTS.md`「狀態要當下查證才說」。第六節開頭「前版只有探針的句子，本版都轉成候選測試」也因此不完整。
- 修法（只改草稿文字）：
  - 第 15 列的紅欄改寫：修前紅來自碼值斷言（實作細節）；去掉碼值與訊息斷言後，修前紅來自 `len(probes)==1`（群組觀察）；共用期限的兩個斷言修前也綠。head 上「屏障重給 5 秒」的突變會被 `len(probes)` 抓到。
  - 「斷言等待期限只給一次 5 秒」改掉：修前也只等一次 5。
  - 共用期限列為沒有修前紅，或補一個 T3 候選（例如卡住讀取執行緒，量各步加總不超過 5 秒），並照實寫進第六節。

## 程式鏡頭

### 候選 T3 先紅後綠（獨立重跑）

| 情形 | 結果 | log |
|---|---|---|
| head＋候選 | `Ran 7 tests … OK` | `head-T3.txt` |
| `scenario_verify.py` 換成 main `16f64b652` | `FAILED (failures=6)`：`'PASS' == 'PASS'` ×3（LIVE_MEMBER、SCAN_FAILURE、WRITER_UNFINISHED）、`I78L_OWNER_IDENTITY_READER_MISSING` ×2、`1 != 2 : I78L_SINGLE_TERMINATE` | `base-T3.txt` |
| 連跑 5 次 | 全 OK，各約 1.5 秒；跑完沒有殘留的 `time.sleep(30)` | `rep1..5.txt` |

### 自選撤回（實作者與前幾輪都沒做過）

| 編號 | 突變（`scenario_verify.py`） | 結果 |
|---|---|---|
| MY2 | `:372` 期限用完仍有存活成員時只 `break`，不設 `cleanup_failed` | 紅：只有 `'PASS' == 'PASS' : I78L_LIVE_MEMBER_NOT_PASS` |
| MY4 | `:376` 掃描丟 `OSError` 時吞掉 | 紅：只有 `I78L_SCAN_FAILURE_NOT_PASS` |
| MY5 | `:377` 最後檢查只看 `readers`，不看 `writer` | 紅：只有 `I78L_WRITER_UNFINISHED_NOT_PASS` |
| MY6 | `:285` 啟動讀不到身分時改成 `owner = None`，不設失敗 | 紅：只有 `I78L_OWNER_UNOBSERVABLE_NOT_PASS` |
| MY7 | `:378` 清理失敗改回逾時那個碼 | 綠（7 OK）。這正是 v7 的設計：`*_NOT_PASS` 不驗碼 |
| MY8 | 把內部函式 `write` 改名 `write_stdin` | 紅：只有 `I78L_WRITER_UNFINISHED_NOT_PASS`。證實測試註解說的「改名時假紅、不會假綠」 |
| MY9 | 群組屏障前重給 5 秒期限 | T3 綠；既有 `H6_SCENARIO_CLEANUP_SHARED_DEADLINE` 紅（見 B1） |

- 每個突變跑完都 `git checkout` 還原，再核 `git status` 只剩候選檔。
- 上層呼叫者沒有吞錯：`_run_bounded` 的 `ModelError` 在 `:666`、`:690` 直接往外拋，`:751` 轉成 `ok:false`。所以「拋錯」等於「不回報通過」，`assertNotEqual("PASS", …)` 的語意成立。

### 受影響的 suite

- diff 只碰測試檔：`tests/integration/` 5 個新檔與 `tests/test_write_safety.js`。v7 只改 T3。
- head＋候選（`logs/suite-py.txt`）：T1、T2、T3、`test_scenario_cleanup_contract`、`test_scenario_verify` 合計 `Ran 52 tests … OK`；`test_write_safety.js` 44／44（`suite-js.txt`）。

### 候選補丁與證據影響

- 沒動 `tests/` 頂層 `*.py`：`git diff --name-only HEAD -- 'tests/*.py'` 0 行。
- `oracle_hash`：`tests/mutation_bridge.py:148-149` 只 `glob` `tests/*.py`、`tests/*.c`（不遞迴）；`tests/integration/` 的檔案不影響突變收據。
- 成本收據：v7 不改產品碼、不新增 canvas 段，不影響。
- 候選新檔不被 root `.gitignore` 擋：套用後 `git status` 列為 `??`。

### 草稿新主張逐條核對（head `991c76b2c`、main LF `公理層.md`，SHA-256 `480708e9b2547b31…`）

- `scenario_verify.py:63-64` `_fail` 拋 `ModelError`；`:253-255` `subprocess.run(taskkill …, check=False)`；`:256-257` 只有 `OSError`／`TimeoutExpired` 才 `process.kill()`；`:284-285` 設 `cleanup_failed`；`:294` 期限起算；`:297-305` `stop_sent`；`:377-382` 順序。都對。
- `model_base.c:497`、`:501`、`:503-505`、`:504`（`1024 * 1024`）、`:508`、`:515`、`:517`：都對。
- `scene-import-bridge.inc:25`、`:30-38`、`:39`（`fclose(file);` 不查回傳）：都對。
- `test_scenario_cleanup_contract.py:148-192`，碼值斷言在 `:187`：對。
- `公理層.md`：`grep -c SCENARIO` 為 0；1 MiB 只在 `:1951`、`:1975`；第一個 `I75` 在 `:2097`；最後一則採納註記在 `:61-63`；`:2122`、`:2124` 對。
- 字母款連號：我另寫掃描，包含 2 格與 4 格縮排，共 16 段，沒有跳號。草稿「全部連號」成立。
- `check_refs.py` 重跑：`refs 257`；被標的只有兩處白話檔（非 ASCII 檔名解析不到，同前版），另 1 處是我沒給 `fix549.patch` 參數。
- 殘留：全稿 `IO` 獨立字 0；`SCENARIO` 只在三個 `H6_SCENARIO_*` 測試名；`BASE_` 0；條文區塊大寫只有 `SVG`、`CSV`；「本款不規定失敗的狀態與診斷碼，兩者依既有條文」在 (a)、(l) 各一次。
- 其他候選沒有以碼掛 I78 名的斷言：T1 不驗碼（檔頭已寫）；T2、T4 不涉及碼。

## Nonblocking

- N1　`io-clause-draft.md:303` 仍寫「斷言名都掛 `I78` 款次」。v7 的 `T3_TIMEOUT_PATH_CONTROL` 刻意不掛，這句要加例外。
- N2　第七節 `:448` 說「本稿不先下判準」，但同段又直接寫「超過 1 MiB … 留 `I33`」。依 I33 原文「已知合法輸入超出執行器資源」大概站得住，不過與「全部交給檢討」的寫法不一致，建議也寫成「依檢討結果」或附理由。
- N3　v7 的 `*_NOT_PASS` 不驗碼，MY7 這類「清理失敗回錯的碼」的突變不再被候選抓到。這是彙整者的決定，草稿第六節已寫明（`codeswap-T3v7.txt`），列出只為留紀錄。

## 未查證

- Windows 的 `taskkill`／`process.kill()` 行為（草稿已標）。
- 第八節步驟 4、5 的落地演練（草稿已標）。
