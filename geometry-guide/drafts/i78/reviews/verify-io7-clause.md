# I78 條文草稿第七版：條文鏡頭對抗驗證（vclause-io7）

- 對象：`scratchpad/io-clause-draft.md`（493 行，SHA-256 `a7bc2c23…c75d2f`，與 fix-io7.md 所記相同）；備份 `fixio/io7/io-clause-draft.v6.md`（`0a239ba3…82be74`，相同）。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。main `公理層.md` CRLF 正規化後 SHA-256 `480708e9b2547b31…`，2982 行，`grep -c SCENARIO` 為 0；#549 的 `公理層.md` 正規化後與 main 逐位元相同。
- 沒推、沒改任何分支、沒留言。主工作樹 `git status --short` 0 行。私有目錄 `vclause-io7/`，暫用的 python 樹已刪。

## 結論

blocking：無。

## (a) 原本推不出的部分是否已拿掉

- v6→v7 條文區塊只改了 (l) 一行（`diff` v6 與 v7 的條文區塊）。拿掉 `UNSUPPORTED（SCENARIO_NATIVE_EXIT）`、「優先於逾時（SCENARIO_NATIVE_TIMEOUT）」，以及無法觀察群組那一點的狀態與碼。
- 條文區塊（`io-clause-draft.md:204-219`）的大寫字詞只剩 `CSV`×3、`SVG`、`Linux`、`World`。採納註記（`:248-251`）沒有大寫字詞。沒有任何碼或狀態詞。
- 新寫法與程式對得上（`991c76b2c:geometry-web/scenario_verify.py`）：
  - 「不論逾時或正常結束都判失敗」：`:377-378` 的清理檢查排在 `:381-382` 的逾時檢查之前，`_fail`（`:63-64`）拋出 `ModelError`。
  - 「無法觀察群組同樣判失敗」：`:284-285`（owner 讀不到）、`:375-376`（掃描 OSError）都設 `cleanup_failed`。
  - 讀寫工作要結束：`:377` 同時看 `readers` 與 `writer`。
  - 終止至多一次：`:297-305` 的 `stop_sent`。
- 「條文全稿不引入任何診斷碼或狀態詞」已落實。有條文依據的部分：「不回報通過」是 I31:1583-1584 的方向；「隔離驗證」這個程序有 I72:2073 承認。

## (b) 有沒有新增推不出的東西

- 條文沒有新增行為：v7 只刪掉碼與狀態，加了一句「本款不規定失敗的狀態與診斷碼，兩者依既有條文」。這句不是行為，寫法同 (a)。
- 候選 T3（`fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`）：
  - 五項 `I78L_*_NOT_PASS` 改成 `assertNotEqual("PASS", …)`。
  - 唯一還比對碼值的是 `T3_TIMEOUT_PATH_CONTROL`，不掛 I78。
  - 測試沒有斷言條文推不出的行為。
- 本次實跑（把 head 的 Python 檔用 `git archive` 取出到私有目錄跑）：
  - head＋T3：`Ran 7 tests … OK`。
  - `:378` 的碼改成別的值：`Ran 7 tests … OK`，代表 T3 不驗碼。
  - 換成 `991c76b2c^` 的 `scenario_verify.py`：`FAILED (failures=6)`，其中有 `'PASS' == 'PASS' : I78L_WRITER_UNFINISHED_NOT_PASS`、`1 != 2 : I78L_SINGLE_TERMINATE`。
- 補丁 `fixio/candidate-tests/all-candidates.patch`：
  - SHA-256 `e3a9bf0a…7a7c1`，與草稿 `:440` 相同。
  - 用臨時 index `read-tree 991c76b2c` 後，`git apply --cached --check` 通過。
  - 套上後的 T3 與候選檔 `cmp` 相同，共 6 個檔。

## (c) AGENTS.md

- `公理層.md` 沒有被改。草稿第八節步驟 1（`:462`）已加入「插入前逐條 diff 給使用者看過並核可」，與 AGENTS.md「條文是驗收基準」的文字對得上。
- 部分核可（`:464-465`）選擇重排，並把重排後的全文併在同一份 diff 再給使用者核可一次，理由寫了。
  - 我掃了 main LF 版全部字母款：11 段，沒有跳號。縮排 2 格的 `:178-183`、`:730-732`、`:1062-1070` 也是連號。
  - `:1998` 的 8 格「(a) 類…」是續行，指 D54 的 (a) 類，不是小款。
  - 「空號沒有先例」成立。
- 本稿沒有新增 UI，不涉及 BACKLOG。

## (d) 是否照決策包與彙整者決定，沒有多做或少做

- 決策包第 13 題建議「IO 片：擬條文給你核，或改回原樣」（`decisions.md:20`）。草稿是給使用者核可的條文，加上逐單元撤回，符合這個建議。
- 彙整者的 (l) 決定、N2–N5、程式鏡頭 N1–N3 都已處理：
  - N3／N4：`:445-449` 改成依 I33 檢討的結果決定。「照第三節的分法」只剩在變更紀錄 `:25` 提到。
  - N5：`:281` 與 `scenario_verify.py:253-257` 逐字核對相符，包括 `check=False` 與只在 `OSError`、`TimeoutExpired` 時才補 `process.kill()`。
  - 程式鏡頭 N1：`scene-import-bridge.inc:25`、`:30-38`、`:39` 核對相符，`git diff 16f64b652...991c76b2c` 這個檔 0 行；已寫進「刻意不寫」，理由成立。
  - 程式鏡頭 N2：`公理層.md:6-63` 有 13 則採納註記，最後一則 GEO-262（`:61-63`）；第一個 `I75` 在 `:2097`，檔頭沒有對應的註記。核對相符。
  - 程式鏡頭 N3：`HeldWriter` 的註解已加。
- 1 MiB 的更正核對相符：`公理層.md` 只有 `:1951`、`:1975` 出現 MiB；上限來自 `model_base.c:504`。
- 其餘 v7 新引用都看過內容，相符：`scenario_verify.py:63-64`、`:284-285`、`:377-382`；`model_base.c:497`、`:501`、`:503-505`、`:508`、`:515`、`:517`；`test_scenario_cleanup_contract.py:148`、`:187`。

## 非阻擋

1. `io-clause-draft.md:409`（第五節共用期限列）寫「這項的修前紅證明的是共用期限與碼的優先順序」，不準確。
   - 修前紅停在 `test_scenario_cleanup_contract.py:187` 的碼值斷言（`impl-io.md:96`：`'SCENARIO_NATIVE_TIMEOUT' != 'SCENARIO_NATIVE_EXIT'`），後面 `:189-191` 的期限斷言根本沒跑到。所以修前紅只證明碼的優先順序。
   - 我另做突變：在 `:367` 群組等待前把 `cleanup_deadline` 重設為「現在＋5 秒」，碼的優先順序不變。結果 `AssertionError: 5 != 1 : H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（`:190`）。這證明 head 上的測試確實守住共用期限。
   - 建議把該列的紅改寫成「修前紅只證明碼的優先順序；共用期限由突變證明」，附上這個突變。
   - 另一個突變：`remaining()` 每次重新起算。測試會無限輪詢，被 `timeout 120` 終止；這不是乾淨的紅。
2. 部分核可時，`物理理由`（`:218`）同時提到寫檔、回覆、暫存與驗證。如果 (l) 或其他款被否決，這行可能指向沒放進去的款。步驟 1 只要求同步改款內交互引用；重排後的全文本來就會重新核可，所以只是漏寫，不會出錯。建議在 `:464` 加「物理理由同步刪改」。
3. `:448` 寫「超過 1 MiB…留 `I33`」，是先下了結論。這一項推得出，因為執行器宣告的容量上限屬 I33「已知合法輸入超出執行器資源」，與「判準未定」不衝突，但最好寫明依據。另外 `:447` 只列建立（EMFILE）、寫出（EFBIG）可能屬 I33；`:517` 關檔失敗也可能是 ENOSPC（磁碟空間，`:228` 的清單內），沒有列。
4. (l) 末句「兩者依既有條文」：既有條文中沒有專門規定驗證清理失敗或逾時狀態的條文。I33 只管資源與精度；程式的 `_fail` 填 clause `I32`（`scenario_verify.py:64`）。這句實際上等於「條文不規定」。可以接受，但讀者可能以為有對應條文。
5. `T3_TIMEOUT_PATH_CONTROL` 排在 `I78L_SINGLE_TERMINATE` 之前斷言。如果實作合法地改了逾時碼（條文不規定），I78 那項會因非 I78 的原因變紅（假紅，不會假綠）。草稿 `:435` 已說明，可以接受。
6. `fix-io7.md` 寫「條文區塊大寫字樣只剩 `CSV`、`SVG`」，實際還有 `Linux`、`World`。這兩個不是碼，屬於小筆誤。
7. `:259` 引用 `test_scenario_cleanup_contract.py:148-192`，但該測試的 `finally` 延到 `:197` 左右，範圍少了尾段。小問題。
