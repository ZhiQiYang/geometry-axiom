# H1：容量 128 整合與驗收交接

本系列依 issue #535 的 H1，以 main
`43d7e01f98515d894cbd3a539391efcb0cc51e7c` 重出，完整取代 PR #526 的
`c00a01b6a92791a34bc5041422cab05f9d84af17`；不以該 PR 的舊基底接增量。
本輪實跑原始輸出、補丁 bytes／SHA-256 與三張整合表交付於 PR #526。
本文件是交接說明，不是正式 CI 收據或使用者實機驗收。

## 六片順序

| 順序 | 內容 |
|---|---|
| T1 | 原 V1 容量／匯入／三面 Chromium 測試、X7 原預算與診斷；保留 main A1V4、timing_profile 及 V1 精確對帳聯集 |
| P1 | 已審 K 16→128、H 同源容量、限定候選內的 bounded marks、精確 kernel pin 與入口清單 |
| T2 | 真實產品的工作量觀測、舊函式 bytes oracle、20／64／128 共享鏈、隨機合法圖、角材等待、真 128 深鏈與預檢 |
| P2 | 每個 placed 輪的就緒 memo、ID／文字索引、網格預檢索引及深鏈暫存分離 |
| T3 | line 容量碼／下一筆診斷、Python 原生能力宣告與具名撤回 |
| P3 | 每筆 line 重置診斷並回 CAPACITY；Python 每次讀同一原生程序的容量；保留原撤回判準並更新精確錨點 |

`current_geometry.c` 保留統一 CRLF。交付的純 LF patch 對該檔使用 Git binary hunk，
解壓後直接 `git apply --check`／`git apply`，不需放寬空白或換行判定。

## 行為與界線

同一專案可以累積 128 條 guide；第 129 條新增仍拒絕，滿額時仍可覆寫既有 id。
本次沒有改其他種類的容量、單次配方的 marks 限制、128 以外的支援範圍或公理層。

`reference_dump` 的索引只加速查找，不重新排序輸出。ready／waiting 的結果僅在固定
`placed` 狀態內共用；輸出一支角材或完整 boundary-pair 後，下一輪重新計算。
文字索引保留原 `app_guide_expression` 的第一個 id 匹配與空字串 fallback。
`grid_subdivision_used` 共用 guide 索引，不排序整批 timber。

工作量界是參照就緒、查找及同次預檢的近線性界；既有材序選擇仍保留，
不宣稱整個 World dump 的所有路徑都線性。量測中的參照呼叫 stack span
也不等於 libc／所有呼叫鏈的總堆疊上界；原 #475 三產品 2 MiB frame 守門另跑。

合法 128 層 guide/spec 深鏈只需要 placement 的存在與 id。P2 使用原有 typed 查詢，
將幾何分支的大型暫存隔離至 noinline helper；正式來源 frame 的求值仍保留。
不提高原 16 MiB 專案堆疊，也不修改 K。

line 的結構化碼只由當筆原生診斷決定；下一筆一般錯誤、成功與解析早退不沿用 CAPACITY。
Python 的實存容量鏡像在 `workspace_view_transport.py`；指定兩個基底均沒有
`framing_template_batch_transport.py`。現在合法 view 請求每次讀既有
`view-capabilities`，沒有數值 fallback 或跨請求快取；pick 路徑不查這個容量。

## 精確 K 與入口

沿用 PR #526 留言 7320172335／7320377315 已審的唯一完整 kernel tree：
`338958e3eb030c9fbd6fd0d29ab7ddd6d404cdf0`。
相對 main tree `f0ceb5f778e97c5af86e642a77bdbcf75af49fbb`，只有
`guides.h` 的 `GEO_GUIDE_CAPACITY 16 → 128`；61 個 blob 的路徑、型別與 mode 不變。
原 I24 歷史 K 零差、當前完整 tree equality 都保留。

`REVALIDATE_SITES` 僅增列 `framing_template_marks` 的一次完整重驗：
23 個位置／26 個呼叫變成 24／27。PUBLISH 11／12、STAGED 8／8、baseline 34 項保留。

## 套用後正式驗收

五個新增 native suite 都由官方 initializer 建立，維持 `pending-ci-census`：

- `py:test_v1_guide_capacity`
- `py:test_v1_guide_import`
- `py:test_x7_performance`
- `py:test_reference_dump_ready`
- `py:test_h1_capacity_contract`

以最後產品來源派發 `Native suite measurement`，從官方 artifact 經
`tests/native_registry.py --import-suite` 導入精確計數與成本。
本機 unittest 的 count／seconds 不得手填進正式宣告。正式 runner、分片與
`test_workspace_historical_budget` 在收據尚未採入前會拒絕 pending，這個守門保留。

具名診斷入口：

```sh
python3 -B tests/diagnostics/h1_readiness_withdrawals.py --help
python3 -B tests/diagnostics/h1_capacity_withdrawals.py --help
python3 -B tests/diagnostics/v1_guide_withdrawals.py --help
python3 -B tests/diagnostics/x7_withdrawals.py --help
```

撤回必須到達具名斷言；編譯、環境、逾時或子程序意外中止不算 assertion 紅。
X7 原 95／4010 ms 門檻、33 操作各三筆，以及既有等待與 golden 不變。

P5091 保留真 Chromium 的 1400／390 px 三面流程：三面各 53 根角材／8 條 guide，
第三面取消、重試、確認，最後 undo／redo。**本輪未在 Chromium 實跑**。
以 `Canvas section measurement` 取得真 count／cost，再由 `canvas_registry.js import-cost`
採入；candidate 的 assertions 0／cost null 是官方 initializer 的待量測狀態。
另見 [V1 真瀏覽器與冷開入口](../tests/diagnostics/V1-BROWSER.md)。

最後來源仍須正式重跑 Mutation evidence、Architecture evidence、原 freshness 守門、
native 十二片及 complete、完整 browser 矩陣與 canvas complete、Win32。
不搬 #526 舊 `.github/evidence/` 原件冒充新來源，也不手改歷史帳本或成本。

閱讀器由套用端執行：

```sh
python3 -B geometry-guide/sync_axiom_reader.py
python3 -B geometry-guide/sync_axiom_reader.py --check
python3 -B tests/test_axiom_reader.py
```

`tests/diagnostics/V1-VERIFICATION.md` 與 `docs/X7-performance.md` 保留來源 PR 的歷史紀錄；
其中舊時間、舊 SHA、舊驗收狀態不能當成本輪結果。真 Chromium、Windows、正式 CI、
RSS／多編輯器總記憶體及使用者實機驗收，未取得本輪原件的項目均為未驗。
