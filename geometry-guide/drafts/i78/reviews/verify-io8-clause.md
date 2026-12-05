# I78 條文草稿第八版：條文鏡頭對抗驗證（vclause-io8）

- 對象：`scratchpad/io-clause-draft.md`（504 行，SHA-256 `a97d9ed0…ae10de6`，與 `fix-io8.md` 相同）；備份 `fixio/io8/io-clause-draft.v7b.md`（495 行，`205e9dd8…f73eb03c`，相同）。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。main `公理層.md` CRLF 正規化後 SHA-256 `480708e9b2547b31…`，2982 行（`vclause-io8-ax.md`）。
- 沒推、沒改任何分支、沒留言。主工作樹 `git status --short` 0 行。私有 worktree `vclause-io8-wt` 已移除；log 在 `vclause-io8-logs/`。

## 結論

blocking：無。

## (a) 原本推不出的部分

- v7b→v8 條文區塊只改 (l) 一行（`io-clause-draft.md:225`）：拿掉「，兩者依既有條文」。我自己抽 4 個 ``` 區塊比對：只有條文區塊不同，採納註記與步驟 2、3 的區塊逐字相同。
- 新末句「本款不規定失敗的狀態與診斷碼」是不規定，不是行為。這句也不排除其他條文適用，所以沒有新增推不出的東西。
- 「沒有專門既有條文」核對：
  - I33:1607「容量與輸出精度不足時回報能力／容量錯誤」、:1608「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED」、:1609「不將能力不足誤報為幾何 INVALID」。行號與草稿 `:269`、`:459` 相符。
  - I31:1583-1584 是輸出完整性；I32:1590 是能力與版本守門。都沒有談驗證清理或逾時的狀態與碼。
  - `991c76b2c:geometry-web/scenario_verify.py:63-64` 的 `_fail` 依狀態填 `I32`／`I31`，是實作。草稿 `:269` 寫法屬實。
- 「隔離驗證」依據 I72:2073 存在。

## (b) 有沒有新增推不出的東西

- 條文：沒有新的行為、拒絕、預設值或提示文字。
- 候選 T3（`fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`，202 行，`9a54c46a…906ef`）只是把路徑對照拆出，沒有新斷言。
  - 候選檔中不以 `I78` 開頭的斷言名只有 `T3_TIMEOUT_PATH_CONTROL`。草稿 `:312` 的例外寫得完整。
- 補丁 `all-candidates.patch` SHA-256 `1a241f90…c443f2`，與 `fixio/io8/all-candidates.v8.patch`、草稿 `:451` 相同。
  - 臨時 index `read-tree 991c76b2c` 後 `git apply --cached --check` 通過。
  - 套用後 5 個整合檔的 blob 與候選目錄 `hash-object` 相同；`6 files changed, 424 insertions(+)`。
  - 與 v7b 補丁去掉 `index` 行比對，只有 T3 段不同（`+1,193` → `+1,202`）。
- 我自己實跑（`unshare -Urm`，`/tmp/geometry-tests` 綁私有目錄；log 在 `vclause-io8-logs/`）：

| 情形 | v7b T3 | v8 T3 |
|---|---|---|
| head＋候選 | `Ran 8 tests … OK`（`head-v7b.txt`） | `Ran 9 tests … OK`（`head.txt`） |
| 換成 `991c76b2c^` 的 `scenario_verify.py` | `FAILED (failures=7)`，含 `109.0 … : I78L_SHARED_DEADLINE`（`pre-v7b.txt`） | 同樣 7 項紅、同樣訊息（`pre-v8.txt`） |
| 逾時碼換成別的值（`:382`） | 紅在 `test_owned_group_is_terminated_at_most_once`，`'SCENARIO_NATIVE_TIMEOUT' != 'SCENARIO_NATIVE_SLOW'`，終止次數那項沒跑到（`codeswap-v7b.txt`） | 只紅 `test_timeout_path_control`；`test_owned_group_is_terminated_at_most_once` 綠（`codeswap-v8.txt`） |
| 刪 `:301-302` 的 `stop_sent` 檢查 | — | 只紅 `1 != 2 : I78L_SINGLE_TERMINATE`（`once-v8.txt`） |
| `:353` 改回 `wait(timeout=5)` | — | 只紅 `106.0 … : I78L_SHARED_DEADLINE`（`wait-v8.txt`） |
| `:357`、`:361` 改回 `join(timeout=1)` | — | 只紅 `108.0 … : I78L_SHARED_DEADLINE`（`join-v8.txt`） |

- 假紅已消除，第七版的修正（B1）也重現了。
- `tests.test_scenario_cleanup_contract`＋`tests.test_scenario_verify`＋T3 合跑：`Ran 49 tests … OK`。
- `fixio/io3/check_refs.py` 對我的 worktree 與 main LF 版：`refs 281 flagged 2`，被標的是 `公理層-白話.md:1442-1443`、`:1445`，與 `fix-io8.md` 相同。
- 本版新改的引用逐條看過內容，相符：
  - `scenario_verify.py:63-64`、`:301-302`、`:353`、`:357`、`:361`、`:377-382`、`:382`。
  - `model_base.c:497`、`:501`、`:503-505`、`:504`、`:515`、`:516`、`:517`。
  - `test_scenario_cleanup_contract.py:148-197`（`:193-197` 是 `finally`，`:199` 是下一個測試）。
- 殘留：
  - 全稿 `(?<![A-Za-z_])IO(?![A-Za-z_])` 0 次。
  - `SCENARIO_` 只出現在 #549 的測試識別字 `H6_SCENARIO_*`（`:267`、`:417`、`:418`、`:448`）。
  - `BASE_` 0 次。
  - 條文區塊的大寫字詞只有 `CSV`×3、`Linux`、`SVG`、`World`。

## (c) AGENTS.md

- `公理層.md` 沒有改（主工作樹 0 行改動；main blob 雜湊同前）。
- 第八節步驟 1（`:473`、`:475`）把刪改後的物理理由放進插入前的逐條 diff，由使用者核可。這符合「條文是驗收基準」：改 `公理層.md` 要逐條 diff 給使用者看。
- 本稿沒有 UI，不涉及 BACKLOG 或 UI 減重。

## (d) 是否照決策包與任務

- 決策包第 13 題（`decisions.md:20`）的建議是「擬條文給你核，或改回原樣」。本稿仍是待核草稿，沒有多做。
- 任務 6 項都已落實，位置如下：

| 任務項目 | 落實位置 |
|---|---|
| (l) 末句 | `:225` |
| 物理理由 | `:473`、`:475` |
| 1 MiB 依據與關檔 | `:456`、`:458`、`:459` |
| 斷言名例外 | `:312` |
| T3 拆開與補丁 SHA | `:423`、`:440`、`:445`、`:449-451` |
| `fix-io7.md` 更正 | `fix-io7.md:18`、`:21`；草稿 `:267`、`:418` |

- (a) 的「兩者依既有條文」沒有改。任務只點名 (l)，理由也寫在 `fix-io8.md` 第 1 節，不算少做。

## 非阻擋

1. 草稿 `:458` 寫「關檔（`:516` 的 `fclose` 送出緩衝內容時，同樣可能 ENOSPC）」，這個機制不成立。
   - `model_base.c:500` 已經 `fflush(dump)`。
   - `:500` 到 `:516` 之間只有 `ftell`、`fseek`、`malloc`、`fgets`，沒有任何寫入。
   - 所以 `:516` 關檔時沒有待送的緩衝內容。
   - 關檔失敗只剩 `close(2)` 本身的錯誤（例如延遲回報的 I/O 錯誤）。
   - 這一節是落地工單，不是條文，而且只寫「可能屬 I33」，所以不阻擋。建議改成「關檔失敗是否屬 I33 一併檢討」，不寫送出緩衝的機制。
2. `fix-io8.md` 第 1 節寫「其餘 7 個程式碼區塊也逐字相同」。實際全稿只有 4 個區塊（8 行 ```），所以其餘是 3 個。這是筆誤，結論不變。
3. 拆開後，`test_timeout_path_control` 證明的是「另一次相同設定的執行」走到逾時分支，不再是 `I78L_SINGLE_TERMINATE` 那一次本身。子程序是 `sleep(30)`、逾時 0.3 秒，結果是確定的，所以可以接受。
   - 測試註解（`:142`）寫「proves the run above reaches the timeout branch」。"the run above" 指 `timed_out_run` 的定義，讀起來可能誤會，可以改成 "the same timed-out run"。
4. `:269` 寫「I33:1607-1609 只管容量與精度不足」。字面屬實，但「逾時」算不算 I33:1608 的「執行器資源」，第七節的 I33 檢討只涵蓋兩個執行器的 I/O 步驟，沒有涵蓋這一項。
   - (l) 新末句是中性的「本款不規定」，不受這個問題影響。只是 `:269` 的說明稍嫌武斷。
