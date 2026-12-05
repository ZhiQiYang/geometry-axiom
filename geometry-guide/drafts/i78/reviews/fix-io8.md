# I78 條文草稿第八版修正紀錄（決策包第 13 題）

- 依據：`verify-io7-clause.md` 非阻擋 1–7、`verify-io7-code.md` 的 B1 與 N1–N3。B1 已由 `fix-io7.md` 末節補 T3 處理；本版先獨立核對那個修正，再處理其餘非阻擋。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- `公理層.md` 沒碰；行號指 main 的 LF 版 `fixio/io4/axiom-main.md`（SHA-256 `480708e9b2547b31…`，與 `git show 16f64b652:公理層.md | tr -d '\r'` 相同）。沒推分支、沒開 PR、沒留言。主工作樹 `git status --short` 0 行。
- 備份（`fixio/io8/`）：
  - 草稿 `io-clause-draft.v7b.md`（SHA-256 `205e9dd8…b73eb03c`，495 行）。
  - 補丁 `all-candidates.v7b.patch`（`a89d2d48…a76e015b`）。
  - T3 `test_scenario_cleanup_observation.v7b.py`（`d17bc558…a490f5`）。
  - `fix-io7.v7b.md`（`b2a5013d…f6b48`）。
- 第八版草稿 `io-clause-draft.md`：504 行，SHA-256 `a97d9ed0642527c978cbffd125f2c2cad89b0e2902893476729ba293cae10de6`。
- 改稿腳本 `fixio/io8/edit_draft8.py`：18 處，每處先斷言舊字串恰好一次。其中 1 處新舊相同，沒有效果，實際改 17 處。另外手改 1 處：`:440` 補上檔名，讓 `:357` 等行號有歸屬。
- 環境：sparse worktree `fixio/io8/wt8-fixio8`（detach 在 `991c76b2c`，套候選）。測試在 `unshare -Urm` 內跑，腳本 `fixio/io8/ns8.sh`：`/tmp/geometry-tests` 綁私有目錄，`/dev/full` 綁 `/dev/null`，先核 `1,3` 才跑。
- 做完已刪 worktree 與私有目錄；`/dev/full` 仍是 `1,7`。log 在 `fixio/io8/logs/`。

## 0　獨立核對第七版驗證後的修正（B1）

我自寫突變腳本 `fixio/io8/mut8.py`，用 regex 計數取代，沒有沿用 `mut7b.py`。

| 項目 | 結果 | log |
|---|---|---|
| 補丁 `a89d2d48…` 套到 `991c76b2c` | 臨時 index `read-tree 991c76b2c` 後 `git apply --cached --check` 通過；worktree `git apply --check` 也通過。套後 5 個整合檔與候選目錄 `cmp` 相同 | — |
| head＋候選 | `Ran 8 tests … OK` | `head-T3v7b.txt` |
| 換成 `991c76b2c^` 的 `scenario_verify.py` | `FAILED (failures=7)`，含 `109.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE` | `m-pre-T3v7b.txt` |
| 撤回 1：`:357`、`:361` 改回 `join(timeout=1)` | 只紅 1 項：`108.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE` | `m-join-T3v7b.txt` |
| 撤回 2：`:353` 改回 `wait(timeout=5)` | 只紅 1 項：`106.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE` | `m-wait-T3v7b.txt` |

- 結論：B1 的修正成立。數字與 `fix-io7.md` 末節相同。
- 我另做了一個逾時碼對調的突變（`:382` 的碼換成別的值），結果是 `test_owned_group_is_terminated_at_most_once` 紅在 `T3_TIMEOUT_PATH_CONTROL`，`I78L_SINGLE_TERMINATE` 根本沒跑到（`m-codeswap-T3v7b.txt`）。這就是下面第 5 項要修的假紅。

## 1　(l) 末句（條文鏡頭非阻擋 4）

- 判斷：成立。
  - 驗證清理失敗或逾時的狀態與碼，既有條文沒有專門規定。
  - I33:1607-1609 只管容量與精度不足。
  - 程式的 `_fail` 依狀態填 clause 欄（UNSUPPORTED 填 `I32`，`scenario_verify.py:63-64`），那是實作。
  - 「兩者依既有條文」會讓讀者以為另有條文規定。
- 改法：拿掉「，兩者依既有條文」。這是本版唯一的條文區塊改動。
- 條文區塊 v7→v8 逐字 diff（第一對 ``` 之間，`fixio/io8/clause-v7-v8.diff`；其他行逐字相同，其餘 7 個程式碼區塊也逐字相同）：

```
-    (l) 方案的隔離驗證（I72）回報任何結果前，須在清理期限內確認本次直接啟動的程序已結束，且送入其標準輸入、讀取其標準輸出與錯誤輸出的工作也都已結束。清理期限自開始清理起算 5 秒，各步共用，不重新起算。期限內未能確認，不論本次是逾時還是正常結束，都判本次驗證失敗，不回報驗證通過。在 Linux 上、且本次驗證自建程序群組時，另有四點：確認範圍擴及該程序群組，含留在群組內的衍生程序；無法觀察該程序群組，同樣判失敗，不回報驗證通過；啟動時已記下帶頭者身分者，送出終止前先核對，身分不符就不送；終止至多送出一次，不重送。其他平台，或未自建程序群組時，本款不規定終止送給哪些程序、送幾次，也不規定衍生程序。本款不規定失敗的狀態與診斷碼，兩者依既有條文。
+    (l) 方案的隔離驗證（I72）回報任何結果前，須在清理期限內確認本次直接啟動的程序已結束，且送入其標準輸入、讀取其標準輸出與錯誤輸出的工作也都已結束。清理期限自開始清理起算 5 秒，各步共用，不重新起算。期限內未能確認，不論本次是逾時還是正常結束，都判本次驗證失敗，不回報驗證通過。在 Linux 上、且本次驗證自建程序群組時，另有四點：確認範圍擴及該程序群組，含留在群組內的衍生程序；無法觀察該程序群組，同樣判失敗，不回報驗證通過；啟動時已記下帶頭者身分者，送出終止前先核對，身分不符就不送；終止至多送出一次，不重送。其他平台，或未自建程序群組時，本款不規定終止送給哪些程序、送幾次，也不規定衍生程序。本款不規定失敗的狀態與診斷碼。
```

- 意思的變化：只少了一個不存在的指向，行為要求一字未動。T3 不驗碼，不受影響。
- 同步：
  - 「刻意不寫」(l) 那點加一小點（`:269`），寫明沒有專門的既有條文，`_fail` 填 `I32` 是實作。
  - 檔頭第八版摘要（`:30-36`）。
- (a) 的同一句沒有改：
  - (a) 的失敗有一部分直接落在 I33:1607-1609（容量不足），句子指向的條文存在。第三節「與 I33 的重疊」也是這樣寫的。
  - 驗證者只提 (l)，任務也只點名 (l)。
  - (a) 的非資源類失敗（例如一般讀取錯誤）有沒有專門條文：未查證，交給第七節的 I33 檢討。

## 2　部分核可時的物理理由（條文鏡頭非阻擋 2）

- 判斷：成立。物理理由（`:226`）講寫出的檔案、程式間的回覆、瀏覽器內的暫存與驗證；有款被否決時，它可能講到沒放進去的款。
- 第八節步驟 1：
  - 第一點（`:473`）的 diff 內容加「刪改後的物理理由」。
  - 第三點（`:475`）加「末行物理理由同步刪改，只講放進去的款（例如 (l) 被否決時，刪掉講驗證的末句）」。
- 這是落地步驟，不是條文區塊。

## 3　第七節的 1 MiB 與關檔（條文鏡頭非阻擋 3、程式鏡頭 N2）

- 「超過 1 MiB 留 `I33`」改成附依據（`:459`）：
  - I33:1607「容量與輸出精度不足時回報能力／容量錯誤」。
  - I33:1608「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED」。
  - 寫明為什麼這一件不必等檢討：檢討要定的是執行時環境耗盡（記憶體、磁碟空間、檔案大小上限、檔案代號上限）算不算。`model_base.c:504` 的 `1024 * 1024` 是執行器自己宣告的固定上限，是 I33 的字面情形。
- 段首（`:456`）「本稿不先下判準」後加括號，指出這唯一的例外，免得前後不一致（程式鏡頭 N2）。
- 可能屬 I33 的步驟（`:458`）：
  - 寫出補「或磁碟空間不足 ENOSPC」。
  - 新增關檔：`:516` 的 `fclose` 送出緩衝內容時，同樣可能 ENOSPC；`:517` 是它的 `I32` 回覆。
  - 兩者都在第三節列的「磁碟空間」範圍內。
- 第七節不是條文，改動不影響條文意思。

## 4　第四節「斷言名都掛 I78 款次」（程式鏡頭 N1）

- `:312` 加括號：唯一例外是 T3 的路徑對照 `T3_TIMEOUT_PATH_CONTROL`，它不是 (l) 的要求，不掛 I78。

## 5　T3 路徑對照排序造成的假紅（條文鏡頭非阻擋 5）

- 選「拆成獨立測試」，不選「只對調順序」。理由：對調後，逾時碼一改，`test_owned_group_is_terminated_at_most_once` 這個測試方法照樣紅，只是失敗訊息換了；拆開後，I78 那個測試方法本身保持綠。
- 改法（`fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`）：
  - 抽出 `timed_out_run()`：子程序 `time.sleep(30)`、逾時 0.3 秒，記錄 `killpg`，照常送出。
  - `test_owned_group_is_terminated_at_most_once` 只斷言 `I78L_SINGLE_TERMINATE`。
  - 新增 `test_timeout_path_control`，跑同一個 `timed_out_run()`，只斷言 `T3_TIMEOUT_PATH_CONTROL`。
  - 檔頭文件字串加一句：路徑對照是獨立測試，逾時碼合法改動時只紅它，不紅任何 `I78L_*`。
  - T3 檔 202 行，SHA-256 `9a54c46a46318f256ae9a4dea4aebed63d73b41c103929ecbbd01ec941c906ef`。
- 先紅後綠（`fixio/io8/logs/`）：

| 情形 | 第七版驗證後 T3 | 第八版 T3 |
|---|---|---|
| head | 8 OK（`head-T3v7b.txt`） | 9 OK（`head-T3v8.txt`）；連跑 3 次全 OK（`rep1..3-T3v8.txt`） |
| `:382` 逾時碼換掉（條文不規定） | **紅**在 `test_owned_group_is_terminated_at_most_once`，訊息 `: T3_TIMEOUT_PATH_CONTROL`，`I78L_SINGLE_TERMINATE` 沒跑到（`m-codeswap-T3v7b.txt`） | 只有 `test_timeout_path_control` 紅；`test_owned_group_is_terminated_at_most_once` 綠（`m-codeswap-T3v8.txt`） |
| 修前 `991c76b2c^` | 7 項紅 | 7 項紅，同樣 7 個 `I78L_*` 訊息；路徑對照修前也綠（修前回逾時那個碼）（`m-pre-T3v8.txt`） |
| 刪 `:301-302` `stop_sent` 檢查 | — | 只紅 `1 != 2 : I78L_SINGLE_TERMINATE`（`m-once-T3v8.txt`），拆開後它仍守得住 |
| `:357`／`:361` 收尾改回 1 秒 | 只紅 `I78L_SHARED_DEADLINE` | 只紅 `108.0 … : I78L_SHARED_DEADLINE`（`m-join-T3v8.txt`） |
| `:353` 等帶頭者改回 5 秒 | 只紅 `I78L_SHARED_DEADLINE` | 只紅 `106.0 … : I78L_SHARED_DEADLINE`（`m-wait-T3v8.txt`） |

- 撤回：把 T3 換回第七版驗證後的檔，就是左欄。碼一換，I78 的測試方法又紅（`m-codeswap-T3v7b.txt`）。
- 受影響的既有 suite（head＋第八版候選）：`tests.test_scenario_cleanup_contract`＋`tests.test_scenario_verify`＋T3，`Ran 49 tests … OK`（`suite-py.txt`）。
- 補丁重產：
  - 先放回第七版驗證後的 T3，`git add -N`＋`git diff` 重產，與舊補丁 `cmp` 相同（`fixio/io8/regen-v7b.patch`）。
  - 換上新 T3 重產：`fixio/candidate-tests/all-candidates.patch`，SHA-256 `1a241f9023fea8497d765de62e464f1c3485796fafa5ab528e86bc413cc443f2`。副本在 `fixio/io8/all-candidates.v8.patch`。
  - 同樣 6 個檔；去掉 `index` 行後逐行比對，只有 T3 段不同（`+1,193` → `+1,202`）。
  - 臨時 index `read-tree 991c76b2c` 後 `git apply --cached --check` 通過。另以 `git apply --cached` 實套，5 個整合檔的 blob 與候選目錄 `hash-object` 相同，`6 files changed, 424 insertions(+)`。
- 放置不變：仍在 `tests/integration/`，不影響 `oracle_hash`（草稿第六節既有說明）。
- 草稿同步：
  - 第五節 `:423`：路徑對照是獨立測試。
  - 第六節 T3 列（`:440`）：9 OK、第八版 log 與突變結果。
  - 新增說明 `:445`。
  - `:449` 寫明路徑對照另跑一次。
  - `:450` 加第八版 log 路徑。
  - `:451` 寫新補丁 SHA 與備份。

## 6　`fix-io7.md` 描述與引用範圍（條文鏡頭非阻擋 6、7）

- `fix-io7.md:18`「條文區塊大寫字樣只剩 `CSV`、`SVG`」：原句保留，後面加括號更正。實際還有 `Linux`、`World`，都不是碼。
- `test_scenario_cleanup_contract.py:148-192`：該測試的 `finally` 在 `:193-197`（`:197` `real_wait(timeout=2)`，`:199` 是下一個測試）。
  - 草稿兩處改成 `:148-197`：`:267`、`:418`。
  - `fix-io7.md:21` 加括號更正。
  - 第五節 `:418` 逐行引用的 `:187`–`:192` 不變，它們指斷言本身，仍正確。

## 自查

- 行號：`fixio/io3/check_refs.py` 對 head＋候選與 main LF `公理層.md`，`refs 281 flagged 2`（`fixio/io8/logs/check_refs8.txt`）。
  - 被標的 2 處同前版：`公理層-白話.md:1442-1443`、`:1445`，非 ASCII 檔名腳本解析不到。已用 `git show 16f64b652:geometry-guide/公理層-白話.md | tr -d '\r' | sed -n 1442,1445p` 看過：`## I77`、`(尚無白話)`、空行、`## R59`。
  - 本版新增或改動的引用逐條看過內容：I33:1607、:1608、:1607-1609；`scenario_verify.py:63-64`、`:301-302`、`:353`、`:357`、`:361`、`:382`；`model_base.c:504`、`:516`、`:517`；`test_scenario_cleanup_contract.py:148-197`、`:193-197`。
- 殘留：
  - `grep -cP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0。
  - `SCENARIO_` 只在三個 #549 既有測試識別字：`H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（3）、`H6_SCENARIO_OWNED_GROUP_DRAINED`（2）、`H6_SCENARIO_BORROWED_GROUP_UNTOUCHED`（1）。
  - `BASE_` 0。
  - 條文區塊大寫字詞：`CSV`×3、`Linux`、`SVG`、`World`。
- 條文區塊之外的改動：第三、四、五、六、七、八節與檔頭，都是說明、落地步驟或測試紀錄，沒有改變任何款的要求。

## 未查證

- (a) 的非資源類失敗有沒有專門的既有條文（第 1 項）。
- T1、T2、T4 本版沒有重跑：補丁中它們的段逐行相同，沒有 native 重建。
- Windows 行為、第八節步驟 4、5 的落地演練：同前版。
