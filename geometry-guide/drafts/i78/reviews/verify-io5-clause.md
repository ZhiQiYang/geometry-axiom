# 對抗驗證：I78 條文草稿第五版（決策包第 13 題）——條文鏡頭

- 對象：`scratchpad/io-clause-draft.md`（454 行，SHA-256 `4d5bb8af…1a02046`）、`fix-io5.md`、`impl-io5.md`、`fixio/candidate-tests/all-candidates.patch`（SHA-256 `ce657155…a7fe3b8`，與報告相符）。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- `公理層.md`：main 與 head 各自 CRLF→LF 後 `cmp` 相同，2982 行（`vio5/ax.md`）。下文 `公理層.md` 行號指這份。
- 沒推、沒改任何分支、沒留言、沒改草稿。主工作樹 `git status --short` 0 行。
- 環境：sparse worktree `vio5/wt`（detach 在 head，套 `all-candidates.patch` 成功）；native 在 `unshare -Urm` 內跑，`/tmp/geometry-tests` 綁 `vio5/priv`。worktree 與 `priv` 已刪；`/dev/full` 仍是 `1,7`。log 在 `vio5/logs/`。

## 結論

- 決策包第 13 題與彙整者對 B1 的決定（選項 (2)）大致照做：(a) 不再規定碼與狀態；全稿沒有獨立的 `IO`；第三節、第七節、T1、第四節否決 A 的寫法一致。
- N-b、N1、N3、N5、N6、N7 都處理了，與程式逐句相符。T1、T3 先紅後綠可重現，我另做一個突變也會紅。
- 1 項 blocking：N8 符號連結的處理。草稿說條文「不背書也不禁止」，但它加的解讀句讓 (c) 禁止程式現在的行為。
- 另有 5 項 nonblocking，列在後面。

## Blocking

### B1　符號連結：照草稿自己的解讀，(c) 會禁止程式現在的行為

- 草稿 `io-clause-draft.md:252`：「條文不背書也不禁止。…(b) 的『目的地』照字面指輸出路徑本身。」
- (c)（`:197`）：「目的地已存在但不是一般檔案（例如資料夾或裝置）時，拒絕輸出，不寫入、不取代、也不刪除它。」
- (b)(c)(d) 是同一個否決單元（`:279`），用同一個詞「目的地」。照 `:252` 的解讀，輸出路徑本身如果是符號連結，就是「已存在但不是一般檔案」。(c) 因此要求拒絕、不取代。
- 程式實際行為：
  - `atomic_output.inc:30` 用 `stat`，會跟著連結判斷；`:59` 的 `rename` 取代的是連結本身。
  - 實作者的探針 log `fixio/io5/logs/probe_symlink.txt`：連結指向一般檔，`finish=ok`，`link regular=y content=NEW`；懸空連結也是 `finish=ok`，連結被換成一般檔。
- 所以 `:252` 說的「條文不禁止」不成立。照它自己的解讀，連結被取代就是違反 (c) 的「不取代」；使用者核可後，#549 現在的行為就是 bug（推不出的行為）。
- 懸空連結也一樣：照字面，路徑項目已存在；但程式把它當成不存在（`stat` 回 ENOENT → `:30` 放行）。
- 修法（擇一，只改草稿文字）：
  - 在 `:252` 寫明 (c) 的「不是一般檔案」是跟著連結判斷（同程式的 `stat`），符號連結不算 (c) 的情形。並把「(b) 的目的地照字面指輸出路徑本身」改成同時說明 (b)(c) 都怎麼解讀。
  - 或刪掉這句解讀，改寫「(b)(c) 的目的地遇到符號連結時，指連結還是指目標，條文不規定」，並在 (c) 的括號例子後加「符號連結不在本款」。
  - 不建議改成禁止：那要改程式，不是照程式實際行為（任務 N8 的要求）。

## 條文鏡頭

### (a) 原本推不出的行為：已移除、改回或改成推得出的形狀

| 項目 | 第五版 | 依據／核對 |
|---|---|---|
| 橋接拒絕帶 IO 碼 | (a) 末句「本款不規定失敗的狀態與診斷碼，兩者依既有條文」（`io-clause-draft.md:195`） | 碼的歸屬回到 I33（`公理層.md:1608-1609`）。`公理層.md` 全檔 `grep -nw IO` 0 行。草稿 `grep -nP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 0 行 |
| 建模執行器要求 UNSUPPORTED | 一併拿掉 | B1 決定只列了五點，清單裡沒有 UNSUPPORTED。照字面拿掉。`impl-io5.md:64` 已寫出要保留時怎麼改。I33 本身也要求 UNSUPPORTED，所以留或拿掉都不衝突 |
| 第七節「橋接 `malloc` 改回 CAPACITY」 | 改寫為「依 I33 檢討兩個執行器各失敗步驟的狀態與診斷碼（與 I78 核不核可無關）」（`:426-429`），理由寫在 `:429` | 照任務擇一，而且寫了理由。範圍從「橋接」擴到兩個執行器並含狀態，理由一致，不算多做 |
| T1 `I78A_BRIDGE_IO_CODE` | 從候選中拿掉（`all-candidates.patch` T1 段沒有 `code` 或狀態斷言；`grep -nE 'IO_CODE\|UNSUPPORTED\|"IO"\|CAPACITY'` 只命中文件字串） | 第四節 `:281-282`：否決 A 時整份 T1 不交。與第六節 `:411-412` 一致（N-a） |

### (b) 補丁有沒有新增條文推不出的行為

- 草稿與候選都不改產品碼，也沒有新的可見文字、新的拒絕或新的預設值。
- (b) 的「或預設的輸出路徑」（N3）：
  - `--out` 在 `current_geometry.c:10589` 解析，`:10848` 起照抄使用者給的路徑。
  - 沒給 `--out` 時，`:10855-10856` 用 `path_beside_source` 組出預設路徑。
  - 兩者都經 `:10861` 呼叫 `emit_svg_three_views`，`:2641` 進 `atomic_output_begin`。
  - 匯出場景檔：`:4735` 存檔對話框 → `:4738` `emit_scene_file` → `:10900` 同一機制。
  - 條文照程式寫，相符。
- (l) 新加的兩句（N5）：
  - 「送入其標準輸入…的工作也都已結束」：`scenario_verify.py:377` 對 `[*readers, writer]` 判 `is_alive`，相符。修前 `991c76b2c^` 只看 `readers`（修前檔 `:279`、`:287`）。
  - 「終止至多送出一次」：`:297-305` 的 `stop_sent`，相符。全檔只有 `:248` 一處 `killpg`。
  - 修前逾時送兩次：修前檔逾時分支與 `finally` 各呼叫一次 `_stop_owned_process`。
- N6：「在 Linux 上、且本次驗證自建程序群組時」對應 `:274` 的 `linux_group = owns_process_group and sys.platform.startswith("linux")`。「未自建程序群組」對應 `:625-627` 的 `owns_process_group=False`。相符。
- N7：物理理由不再用絕對句；仍是理由，不是可測的行為。
- 候選 T3 的兩項新斷言都對應 (l) 的新句。

### (c) AGENTS.md

- `公理層.md` 沒動：main 未移動；主工作樹 0 行變更；草稿只在 scratchpad。
- 沒有 UI 改動，不涉 BACKLOG 或常駐說明。
- `git ls-remote origin 'refs/heads/claude/*'` 沒有 io5／i78 的分支。`fixio/io5/` 下沒有殘留的 `wt`、`priv`。
- 第八節（N1）的先例都核對過：
  - `4423f5b76`、`e06a329c5`、`686a17e68` 都在 main 祖先鏈上。
  - `e06a329c5` 九條都只寫「(尚無白話)」。
  - main `公理層-白話.md`（LF）：`:1442` 是 `## I77`、`:1443` 是「(尚無白話)」、`:1445` 是 `## R59`。
  - `sync_axiom_reader.py:789-798` 的 `source_plain`，缺段時丟 `Missing plain explanations`。
  - 三條指令與 `READER-BUILD.md` 相同（後者寫 `python`，草稿寫 `python3`，沒有影響）。
- 第八節的缺口見 nonblocking N2。

### (d) 拍板結果是否照建議欄落實

- 決策包第 13 題建議：「IO 片：擬條文給你核，或改回原樣」。本稿是擬條文路線，各單元另有撤回補丁，兩條路都保留。549-29、549-25 不在本任務範圍。
- 彙整者的 B1 決定：照做（見上面 (a) 表）。N-d 沒處理，照指示。
- 多做的只有拿掉 UNSUPPORTED。這是照決定字面做的，也已列給彙整者。

## 程式鏡頭（獨立重跑）

| 測試 | 結果 | log |
|---|---|---|
| T3 head＋候選 | `Ran 7 tests … OK` | `vio5/logs/T3-head.txt` |
| T3，`scenario_verify.py` 換成 `991c76b2c^` | `FAILED (failures=6)`，含 `1 != 2 : I78L_SINGLE_TERMINATE`、`'SCENARIO_NATIVE_EXIT' != 'PASS'`（writer 項） | `vio5/logs/T3-pre.txt` |
| 自選突變：`stop()` 送出後把 `stop_sent` 設回 False（實作者沒做過） | `FAILED (failures=1)`：只有 `1 != 2 : I78L_SINGLE_TERMINATE` | `vio5/logs/T3-mut-reset.txt` |
| T1 head＋候選（私有 namespace） | `Ran 4 tests … OK` | `vio5/logs/T1-head.txt` |

- 每個突變跑完都 `git checkout` 還原。
- 行號自查：用實作者的 `check_refs.py` 對 head＋候選重跑，`refs 236 flagged 2`。被標的 2 處是 `公理層-白話.md`，原因是非 ASCII 檔名，我已用 `git show … | sed` 親自看過。新增的引用逐條看過內容：`web_bridge.c:1049-1083`、`model_base.c:494-518`、`test_dump_io_contract.py:10-14`、`:109`、`scenario_verify.py:205`、`:221`、`:253-257`、`:274`、`:294`、`:297-305`、`:341`、`:369`、`:377-378`、`:381-382`、`:625-627`、`atomic_output.inc:30`、`:59`、`:67`、`:79`、`公理層.md:77`、`:1608-1609`、`:2116`、`:2122`、`:2124`、`:2139-2140`，都對。

## Nonblocking

- **N1　第五版變更摘要說得太滿，(l) 也引入新詞彙。**
  - `io-clause-draft.md:14` 說「全稿不再要求任何診斷碼值」，但 (l)（`:206`）仍要求 `UNSUPPORTED（SCENARIO_NATIVE_EXIT）`，並寫「優先於逾時（SCENARIO_NATIVE_TIMEOUT）」。
  - `公理層.md` 全檔 `grep -c SCENARIO` 為 0。所以 (l) 一樣會首次在公理層引入診斷碼，和 B1 拿掉 IO 的理由（不首次引入新詞彙）同類。
  - 這是第四版以前就有的內容，不在本輪範圍。建議把 `:14` 改成「(a) 不再要求任何診斷碼值」，並在第三節或「刻意不寫」說明 (l) 的兩個碼是新詞彙，請使用者一併看。
- **N2　第八節第 1 步漏了 AGENTS.md 的「逐條 diff 給使用者看過」，而且部分核可時款次重排的全文使用者沒看過。**
  - `:436` 寫「核可哪幾款就只放哪幾款，款次依序重排，不留空號」。重排後 (b) 會變成 (a)，以此類推，這份全文和使用者核可的不同。
  - AGENTS.md 要求改 `公理層.md`「逐條 diff 給使用者看過」。決策包第 1 題也顯示使用者在意逐字。
  - 建議補一句：插入前把實際 diff（含重排後的款次與採納註記）給使用者核可。或者不重排，保留原字母。
- **N3　第七節 clause 欄工單仍然先下了判準，和同節新工單矛盾。**
  - `:422` 把建立（`:497`）、寫出（`:501`）改指 `I78`；`:424` 寫「`:508`（`malloc`）是資源不足，留 `I33`」。
  - 但 `:216-217`、`:427` 寫：建立（EMFILE）、寫出（EFBIG）也可能屬 I33，判準未定。
  - 這正是 `:429` 批評第四版的「先下了判準」。建議 `:421-424` 改成「依第七節 I33 檢討的判準決定改指 I78 或 I33」。
  - 不是條文，(a) 也不規定 clause 欄，所以不擋。
- **N4　`:423`「照第三節的分法」沒有對應。** 第五版第三節（`:213-217`）只談 `ftell`、`malloc`、建立、寫出，沒有談倒帶。建議改成直接陳述，或刪掉「照第三節的分法」。
- **N5　`:259` 的 Windows 描述不夠精確。**
  - 草稿寫「`taskkill` 失敗後另以 `process.kill()` 補一次」。實際上只有 `subprocess.run` 拋 `OSError` 或逾時才補（`scenario_verify.py:256-257`）；`taskkill` 回非零（`check=False`）不會補。
  - 這段只放在「刻意不寫」，不影響條文。

## 未查證

- Windows（`_wstat64`／`MoveFileExW`）遇到符號連結的行為（草稿已自標）。
- 第八節在 `公理層.md` 副本上試插並重建閱讀器能不能一次過（草稿已自標；本次也沒試）。
- `run_all.py` 對 `tests/integration/` 新檔的登錄、P5356 在 Chromium 的執行（草稿已標需要維護方）。
