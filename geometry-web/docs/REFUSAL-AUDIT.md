# Z4 拒絕出口稽核：盤點與第一切片

本文件對應 [工作包 Z4](https://github.com/ZhiQiYang/geometry-axiom/issues/492)；共同交付規則見 [#454](https://github.com/ZhiQiYang/geometry-axiom/issues/454)。固定產品基底為 `f9c911cb17028e1fac633f15a0823f839de00ede`，盤點日期為 2026-11-28。本文是開發者的證據索引與後續工作清單，不是新增規範；行為仍以 [公理層.md](../../公理層.md) 為準。給使用者的處理方式另見 [REFUSALS.md](REFUSALS.md)。

**本片包含下述來源範圍的靜態盤點、十個選定拒絕分支的原生／呈現層動態驗證，以及兩尺寸 Chromium partial；尚未完成逐出口動態稽核，也未達 L4。** 依 [需求帳.md](../../需求帳.md) 的定義，本文件不提升 R17、D17 或其他需求的 L 等級；局部瀏覽器測試不等於完整 CI 或使用者驗收。

## 1. 證據種類與可下的結論

| 種類 | 本片內容 | 能證明與不能證明的範圍 |
|---|---|---|
| 固定版本靜態盤點 | [掃描器](../../tests/diagnostics/z4_refusal_inventory.py) 讀指定 Git commit 的來源與架構片段 | 可定位已辨識的輸出、例外、失敗回傳及待分類位置；不證明 App 可達性、最終顯示文字、零寫入或恢復操作。 |
| 手動追查來源 | 本文第 4 節將 kernel status、模板訊息、bridge 與出貨 consumer 串起來 | 可解釋來源中的分支與文字；沒有執行個案時仍標為源碼候選。 |
| 真原生動態驗證 | [test_refusal_diagnostics.py](../../tests/test_refusal_diagnostics.py)、[十案字面夾具](../../tests/fixtures/z4_refusal_cases.json) | 十個真 bridge 拒絕、正式狀態與歷史比較、修正後原生續行；不代表相同代碼的所有變體或全部產品拒絕。 |
| 出貨呈現 consumer | [z4_refusal_render.js](../../tests/helpers/z4_refusal_render.js) 執行現行 `confirmReferenceImpact` 與 `GridRuleLines.rows` | 使用真 native 回覆，驗主文、原文保留、確認停用、取消與重新開啟。DOM／adapter 是明示測試邊界，不是真瀏覽器、真 HTTP 或版面證據。 |
| 真 UI 局部測試 | [P4924.js](../canvas_sections/P4924.js) | 在真 Chromium 以 CDP 操作來源規則與網格查詢。兩尺寸的局部測試不等於正式成本量測或完整分片驗收。 |

掃描報告的 `runtime_verified_sites` 保持 **0**：掃描器本身從未觸發產品。本文與測試收據另行記錄十案，不手改靜態報告將未驗位置改成已驗。

## 2. 固定 main 的掃描結果

以下數字直接取自此次生成的 `z4-inventory-main.json.summary`。`sites` 是原始碼位置，`candidates` 是須再分類的位置；它們不是使用者可見拒絕的總數，也不能合計後當作端到端測試分母。

| 指標 | 實跑值 |
|---|---:|
| 納入且完成掃描的來源檔 | 609 |
| 其中產品來源／開發工具來源 | 365／244 |
| 排除的來源檔 | 4,898 |
| 靜態出口 `sites` | 5,012 |
| 其中產品出口／開發工具出口 | 4,154／858 |
| 待分類 `candidates` | 8,994 |
| 不同字面代碼 token | 566 |
| 同碼而字面文字不同的群組 | 203 |
| 有詞法缺口的來源檔 | 70 |
| 模板插值缺口紀錄 | 2,093 |
| 未解析的平台／啟動／重現腳本 | 9 |
| 掃描器動態驗證出口 | 0 |

### 執行層與字面文字

| 靜態出口所屬執行層 | 數量 |
|---|---:|
| native | 951 |
| bridge | 340 |
| host-python | 1,035 |
| frontend | 1,828 |
| developer-tool | 858 |

| 出口字面文字的詞法分類 | 數量 |
|---|---:|
| `code-literals-only` | 139 |
| `contains-chinese` | 2,221 |
| `no-chinese-literal` | 2,137 |
| `dynamic-or-absent` | 515 |

這裡的「含中文」不等於中文說明正確，「只有代碼」也不等於使用者最後只看到代碼。呼叫方可能轉譯、補上下文，甚至根本不顯示該回傳；必須追到 consumer 才能判斷。`R386_*` 另有 registry／工具鏈用途，不能因名稱就算成 App 拒絕或公理 `R386`。原文中的條號只在掃描器確認 [SSOT](../../公理層.md) 確有定義時連結，未由動態傳播推測條文。

### 明示盲點

掃描器使用 Python AST 與 C／JS 詞法掃描，不執行前處理器、完整 C／JS 型別解析或呼叫圖。條件編譯的兩邊、未呼叫函式、success status、查詢未命中的 `return false/NULL` 都可能需要另行分類。70 檔中的 **2,093 筆 `template-interpolation`** 是這次已列出的詞法盲點；插值內的呼叫、動態組合訊息與其 consumer 不能宣稱已完整解析。掃描結果已逐檔保存 `gaps`，沒有把缺口當作空集合。

九個未解析腳本如下，包含歷史重現工具，**不表示這九個都是出貨入口**：

- [geometry-core/framing-template/core-probe/run_probe.sh](../../geometry-core/framing-template/core-probe/run_probe.sh)
- [geometry-web/_b3.bat](../_b3.bat)
- [geometry-web/build.bat](../build.bat)
- [geometry-web/docs/issue123-c-pending-tests/repro/run_cdp.sh](issue123-c-pending-tests/repro/run_cdp.sh)
- [geometry-web/docs/issue123-c-pending-tests/repro/run_space.sh](issue123-c-pending-tests/repro/run_space.sh)
- [geometry-web/docs/issue123-c-pending-tests/repro/svc.ps1](issue123-c-pending-tests/repro/svc.ps1)
- [geometry-web/docs/issue123-evidence/repro/start-service.ps1](issue123-evidence/repro/start-service.ps1)
- [geometry-web/start-space-model.ps1](../start-space-model.ps1)
- [geometry-web/start.ps1](../start.ps1)

## 3. 六類問題的分類結果

「已確認」必須附驗證層；「源碼候選」表示已有位置與理由，但未走實際產品路徑；「未確認」不表示沒有問題。

| 問題類型 | 本片判定與證據 | 尚不能下的結論 |
|---|---|---|
| 只有代碼、沒有可用說明 | **已確認，原生＋出貨呈現 adapter：** 十案在基底的真 consumer 中沒有完整「位置／原因／修改」；前八案主要為 clause、英文預期及 native raw，後兩案直接丟查詢 raw。第一片改善這十案。 | 全局 139 筆 `code-literals-only` 尚未逐筆確認使用者實見；不可宣稱已全部修完。 |
| 說明與實際原因不符 | **源碼候選：** `app.js` 第 5159–5161 行把任何含 `V_CUT_PRIORITY` 的字串加上「貼外輪廓邊的角材要選『邊框材』」。但該碼也來自角材之間優先級比較等其他原因。詳見下段。 | 未實跑這條 App 錯因路徑，不列為本片已動態確認的產品缺陷，也不順手修。 |
| 同一原因多種說法 | **源碼候選：** 203 個同碼不同字面群可供核對。`SOURCE_KIND` 的來源型別與缺 `/2` 能力就是不同原因；`INDEX_RANGE` 的子線索引與 signed-int64 邊界也須分開。 | 同碼不同文字不等於同因，不把 203 群直接定為矛盾。尚未完成語意去重。 |
| 拒絕後其實已寫入 | **已確認，限本十案：** 真拒絕與適用的取消後，World、live history、相關 metadata、修訂號比較一致；另有公開場景／引用／配號與歷史觀測。 | 本十案未見此缺陷；其他出口、群組內已有成功子交易、網路結果未知與確認後讀回失敗均不能推廣為零寫入。 |
| 拒絕後 UI 卡住 | **已確認，限 adapter／native 續行：** 前八案真拒絕回覆可取消，出貨對話框可再次開啟且接受修正候選；後兩案修正查詢可返回結果。本十案在此層未見無法繼續。 | 真 Chromium 尚未跑；其他工作區仍未確認。既有 PF-6 owner／cleanup 問題在途 PR 已有修正，本片不重做。 |
| 沒告訴使用者怎麼修 | **已確認，原生＋出貨呈現 adapter：** 十案的基底缺少可用的修正說明；本片補入來自既有契約的下一步。 | 靜態 `repair_hint_literal` 只是關鍵詞，不能把含「請」或「重新」的全部出口判成合格。 |

### V_CUT_PRIORITY 的來源級錯因風險

[app.js](../app.js) 的 `feTimberPlaceErrorMessage` 在第 5159 行用 `err.includes("V_CUT_PRIORITY")` 判斷，並一律標記角色欄位。與此同時，[contacts.c](../../geometry-templates/woodworking/native/contacts.c) 第 77 行的同碼訊息指出「擋面擁有者優先級必須嚴格小於自己」，掃描候選 ID 為 `Z4-59637a5ebc04059df685`；第 47 行則是外輪廓邊尚未鋪邊界材，候選 ID 為 `Z4-8502fe66c3d42f826f1e`。[contact_world.c](../../geometry-templates/woodworking/native/contact_world.c) 第 427 行另有固定段端點裸露 RC 面的原因，候選 ID 為 `Z4-7385b572184ba27fcced`。

因此，同一段前端說明有把不同原因歸為「改角色」的風險；[I19](../../公理層.md) 本來就分別規定數值優先級、外輪廓與固定段例外。這是來源文字與分支的可核對證據，**尚未確認上述 native 分支在實際 App 操作中都經過該函式**。本片只回報，不改條文、不改角色政策，也不把來源推論寫成已實機重現。

### 在途 PR 與零寫入措辭

[PR #469](https://github.com/ZhiQiYang/geometry-axiom/pull/469) 在本次檢視的 head `2b5a8d187265ad1e561e4cf4fffd2fbc6cb8e79d` 已包含 PF-6 表單退役、cleanup token 保留相關修正；先前問題與 T36／T39 修復紀錄見 [該 PR 的後續說明](https://github.com/ZhiQiYang/geometry-axiom/pull/469#issuecomment-7230406609)。該修正不是本文件固定 main 的既有能力，本片也不重寫相同交易 owner。

本片不把所有錯誤都改寫成「沒有變更」。[D61](../../公理層.md) 允許群組內先前成功子指令配置的序號在群組回滾後不返還；網路確認回覆未取得時，結果須依同一回執核對；[framing-template-workspace.js](../framing-template-workspace.js) 第 113 行也明確區分「骨架已確認」與其後畫面重讀失敗。[I54](../../公理層.md) 的承載比較紅項不等於所有情況都禁止保存。這些分類不能被通用中文包裝抹平。

## 4. 首十案：真分支、掃描 ID、SSOT 與 consumer

下表行號都指固定基底，不以 P 加行後的位置代替。所有 `Z4-*` ID 都取自本次 JSON；下面標示的 native 分支在掃描器中屬 `candidates`，由本片的手動追查與動態測試補證，而不是擅改原始盤點狀態。

前三案由 [grid_store.c](../../geometry-core/kernel/grid_store.c) 產生 enum status，再由 [grid_rules.c](../../geometry-templates/woodworking/native/grid_rules.c) 第 24／26／27 行轉成字面碼，第 33 行呼叫共用錯誤出口。共用呼叫的候選 ID 是 `Z4-25d71782fb7741c529cc`，第 15 行 `I25a: %s source %u rule %u` 格式化位置是 `Z4-c15b21790a514aad7ede`。掃描器沒有直接把這三個動態 `code` 解成獨立輸出列，不能只搜尋 `codes` 欄就宣稱不存在。

| 測試 ID／代碼 | 真實觸發條件與分支 | 掃描候選 ID | SSOT |
|---|---|---|---|
| `Z4_01_DIVISION_NOT_EXACT` | 來源格距 600／400，建立 7／2 等分；`grid_store.c:356` 回 `GEO_GRID_STORE_RULE_NOT_DIVISIBLE`，模板第 27 行轉碼。 | `Z4-aca38dd689985738549b` | I25a；D19a、D29 的完整 pitch 與精確等分。 |
| `Z4_02_DIVISION_RANGE` | 建立 1／1 等分；`grid_store.c:353` 的「至少一軸大於 1」失敗，第 26 行轉碼。 | `Z4-745d3ae7a7b270e41d43` | I25a：各軸 1…65，至少一軸大於 1。 |
| `Z4_03_SOURCE_KIND` | 雙軸 explicit／legacy-finite 來源建立規則；`grid_store.c:344` 回 `GEO_GRID_STORE_RULE_SOURCE`，模板第 24 行轉碼。不是缺 `/2` 能力變體。 | `Z4-f28a26acc2ff9f01cba4` | I25a：缺軸、legacy-finite、相位差的限制；REPEAT_PANEL 能力另驗。 |
| `Z4_04_RULE_OVERLAP` | 已有 all-cells key 1，再新增 all-cells key 2；`grid_store.c:365` 與 `grid_rules.c:30`。 | `Z4-92e759f4a1452c90a3cf`；`Z4-66645bcbb230d42b837c` | I25a：同來源 all-cells 與其他規則互斥，同 cell 不得重疊。 |
| `Z4_05_RULE_REFERENCED` | guide 1 已引用 key 1 的子線，修改等分數；`grid_rules.c:98–99` 的 `wood_grid_rule_change_allowed`。 | `Z4-d2eadf6c7767b30f98fb` | I25a：有正式引用時不能改等分數、selector 或刪除；名稱可改。 |
| `Z4_06_RULE_MISSING` | 來源只存在 key 1，指令明示修改 key 2；`grid_rules.c:205–206` 的編輯入口。 | `Z4-ea0ccc62c1f160e05d73` | D19a／I25a：規則身分與有效引用。 |
| `Z4_07_MANUAL_CONFLICT` | 父網格 10 的 cell (-2, 1) 已有手動子格 11，再建立命中該格的來源規則；`grid_rules.c:119–122`。 | `Z4-3febef23f2c26468a129` | I25a：來源規則與手動子格雙向衝突檢查。 |
| `Z4_08_INDEX_RANGE` | 角材 9 引用 3 等分的 u 子線索引 2；可用內線索引為 0、1，`grid_rules.c:186–187` 拒絕。 | `Z4-1f29c9332d44d3fdb071` | I13／I25a、D19a：正式子線 tuple 必須存在。 |
| `Z4_09_SELECTOR_MISS` | 規則只涵蓋 cell (-2, 1)，查 cell (-1, 1)；`grid_rules.c:169` 的 `geo_grid_rule_matches` 失敗。 | `Z4-ebb700cbf2e33a72c80f` | I25a；R32 唯讀查詢。 |
| `Z4_10_QUERY_CAPACITY` | 2×2 格距，exact 查 rect (0, 0, 2050, 2)，需要 1025 格而 limit 1024；[grid_subdivision_query.inc](../../geometry-core/grid_subdivision_query.inc) 第 246 行。 | `Z4-7c136f50e569d1f8d1e3` | R32、I32／I33：完整數量與宣告容量；sample 不能冒充 exact。 |

### 呈現 consumer 與位置資訊

前八案的真 bridge 回覆送進出貨 [reference-ui.js](../reference-ui.js) 的 `confirmReferenceImpact`；其原本主文是 clause／expected／actual，P 才經 [refusal-messages.js](../refusal-messages.js) 增加中文「位置／原因／修改」。原始 `code`、clause、expected 與 actual 仍在診斷細節，不改 native payload 或確認條件。

後兩案送進出貨 [grid-rule-lines.js](../grid-rule-lines.js) 的 `rows`；基底的直接 throw 是 `sites` ID `Z4-3032b52ecf77fe3e3240`。同檔的實際 `query()` 與 `readNative()` 接線，以及 [grid-system-workspace.js](../grid-system-workspace.js) 的錯誤呈現亦保留上下文；未知訊息仍保留原文。有限 DOM 的 `rows()` 呼叫不是整條 App 驗證；另外以 P4924 實跑 `query()` 的指定主格拒絕，核對檢查器與畫布兩個出口的分行與零寫入。

| 案例 | 主文的真實位置來源 | 已跑的 consumer 邊界 |
|---|---|---|
| 01、02 | native raw 的來源 0／規則 1 | 真 preview → `confirmReferenceImpact`；取消後修正 3／2 可確認。 |
| 03 | native raw 的來源 0；rule 0 是未定位規則的 sentinel，不顯示為規則 0 | 真 preview → `confirmReferenceImpact`；改用新建合格來源 1 後可確認。 |
| 04 | native raw 的來源 0／規則 1、2 | 真 preview → `confirmReferenceImpact`；改編輯既有規則後可確認。 |
| 05 | native raw 的來源 0／規則 1；夾具的 guide 1 是觸發證據，不因 raw 未列出就憑空加入位置 | 真 preview → `confirmReferenceImpact`；先解除夾具引用後可修改。 |
| 06 | raw 只有 `I25a: RULE_MISSING`；來源 0／規則 2 來自同一 native preview 的原指令 | 真 preview → `confirmReferenceImpact`；改選存在的 key 1 後可確認。缺可信上下文時保持 raw。 |
| 07 | raw 的來源 0／規則 1／父網格 10／cell (-2, 1)／手動子格 11 | 真 preview → `confirmReferenceImpact`；移除衝突的夾具子格後可確認。對另一方向的新建手動子格候選也使用中性衝突說明。 |
| 08 | raw 的來源 0／規則 1；角材 9、cell (-2, 1)、u、索引 2 由同一 preview 的放置指令取得 | 真 preview → `confirmReferenceImpact`；改為存在的索引 0 後可確認。 |
| 09 | raw 的來源 0／規則 1；cell (-1, 1) 是該次真 query target | 真 query → `GridRuleLines.rows`；查回規則涵蓋的 cell 後返回線段。 |
| 10 | raw 的 1025／1024；來源 0／規則 1 是該次真 query target | 真 query → `GridRuleLines.rows`；縮小矩形後返回完整結果，查詢本身不寫 World。 |

這十案是首批已建立真夾具的拒絕分支，不是憑靜態掃描完成的全產品嚴重度排名。以相近來源規則集中成首片，可保留一條可核對的 native → bridge → consumer 鏈；其他代碼家族仍列在後續片。

## 5. 逐位元證據的準確邊界

[z4_history_bridge.c](../../tests/diagnostics/z4_history_bridge.c) 是 test-only observer，直接 include 未改動的正式 bridge。它只在輸入邊界處理觀測命令，不替換產品驗證或寫入狀態。[build helper](../../tests/helpers/z4_history_bridge.py) 沿現行 bridge 編譯設定與來源指紋另編 observer；正常出貨 bridge 也由同一測試套件獨立執行，沒有把 test-only 命令放進產品。

此次 Linux 建置的 `sizeof(World)` 是 **7,061,472 bytes**。十案拒絕前都有非空 undo 與 redo，沒有開著的 group。比較使用 `memcmp`，範圍是 World 本體與所有**有效占用的** undo／redo snapshot；同時比較 snapshot size、capacity、count、head、group flags、definition revision。歷史資料大小如下；這是本次建置的觀測值，不是跨平台 ABI 或產品容量規格。

| 案例 | World bytes | live history bytes | undo／redo |
|---|---:|---:|---:|
| 01、02、03 | 7,061,472 | 21,184,416 | 2／1 |
| 04、06、09、10 | 7,061,472 | 28,245,888 | 3／1 |
| 05 | 7,061,472 | 63,553,248 | 8／1 |
| 07 | 7,061,472 | 56,491,776 | 7／1 |
| 08 | 7,061,472 | 91,799,136 | 12／1 |

前八案在拒絕後與取消後各比較一次，後兩案在唯讀查詢拒絕後比較。十案收據的 World／history／metadata／revision 比較皆一致；另執行成功修改的正控制，證明 observer 能辨識狀態與歷史變更。每案的 SHA-256 只是輔助收據，測試不是只比較雜湊。

另一路正常 bridge 測試比較 `dump` UTF-8 bytes、`objects`／`references`／`newid` 的 wire bytes 與 revision；獨立 control session 和拒絕 session 逐步走過公開 undo／redo，核對完整可觀察狀態。這些都是隔離測試服務，不重置使用者服務。

不在上述逐位元宣稱內的項目包括：未使用 ring slots、record rollback scratch、preview allocation、全程序記憶體、任意檔案或 localStorage、群組內先前已成功的子交易，以及十案之外的失敗出口。D61 的序號紀律與網路未知結果不被此測試改寫。P4924 對 App `ContextHistory` 使用真 entry 身分與 frame pin；它不把 JavaScript JSON 序列化當成 native history bytes。

## 6. 第一片的呈現規則與接線範圍

本片僅對已知完整 raw 形狀套用解說：主文說明位置、拒絕原因與可自行執行的修正；條文與原文在次要診斷區保留。來源／規則、cell 與角材位置只取 native raw 或同次操作的可信上下文，不以代碼名稱猜位置，不以相近座標改綁引用。原文或後綴不認得時維持原有呈現，不把缺能力、超容量、幾何非法與網路未知混成一類。

P 不修改 native raw、API schema、原生判定、規則定義、確認／取消 owner、receipt 或正式歷史。`DIVISION_NOT_EXACT` 沒有自動取整或改等分；`SOURCE_KIND` 不把 legacy 來源自動改成無限；`MANUAL_CONFLICT` 不自動刪除物件；`QUERY_CAPACITY` 不把 sample 當完整查詢。

出貨載入由 [index.html](../index.html) 在既有呈現 consumer 前載入 formatter。[架構來源片段](../../geometry-core/domain-decoupling/product-architecture.d/sources/geometry-web/refusal-messages.js.json) 把 formatter 登記為 H 層來源；沒有排除產品檔來通過守門。`GridRuleLines` 以既有環境判斷使用 CommonJS 或 `window` 的 formatter；不修改 runtime policy 或架構掃描規則。

## 7. 登錄、執行與產物紀律

- [py__test_refusal_diagnostics.json](../../tests/suites.d/py__test_refusal_diagnostics.json) 與 [py__test_refusal_inventory.json](../../tests/suites.d/py__test_refusal_inventory.json) 是新的 suite 來源片段；不改合併大表。兩者 census 都是 `pending-ci-census`。
- diagnostics suite 的初始化輸出原為 `needs_node: false`；因它確實執行 Node 出貨 consumer，**新增片段的 `execution.needs_node` 已明確修正為 `true`**。這是執行依賴的來源聲明，不是 count／cost／receipt，也不是修改既有 suite；不能聲稱該欄位是未經修改的初始化原件。
- [P4924.json](../cdp_sections.d/P4924.json) 由原版 `node geometry-web/canvas_registry.js stage-module --id P4924` 生成。`assertions: 0` 是未驗收占位，`cost`／`balance` 均為 `null`；本片沒有手填測量值。
- [P4924 架構排除片段](../../geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-web/canvas_sections/P4924.js.json) 由原版 fragment 產生器輸出，精確綁定該 test-only module 的 LF SHA-256；它不排除 `refusal-messages.js` 或其他產品來源。
- 沒有手寫衍生 registry 大表、mutant results、架構 scan／receipt、`.github/evidence` 或正典閱讀器。完整原始命令、exit、先紅後綠與具名撤回結果放在本次交付索引；本文不重填尚未封存的撤回結果。

P4924 在 1400×900 與 390×844 以真 CDP 輸入操作：新專案 → 建立來源 → 7／2 拒絕 → 返回修改 → 3／2 成功 → 第二條「每個主格」規則衝突 → 返回修改 → 編輯既有規則成功。查詢段另以原生夾具準備指定主格的網格，再從面內檢查器點「完整定位這一格」取得真 `SELECTOR_MISS`；檢查兩個出口的文字及實際行位置。這是 Chromium partial，正式 count／cost 仍須沿現行 canvas measurement 流程量測。

## 8. 重產靜態報告與雜湊

在 repo 根目錄執行以下原命令；報告寫在 repo 外，避免把手動整理文件冒充掃描器產物：

```sh
python3 -B tests/diagnostics/z4_refusal_inventory.py \
  --ref f9c911cb17028e1fac633f15a0823f839de00ede \
  --json ../delivery/z4-inventory-main.json \
  --markdown ../delivery/z4-inventory-main.md
```

此次執行 `exit_code: 0`，沒有 timeout。原件雜湊：

| 原件或輸入 | SHA-256 |
|---|---|
| `z4-inventory-main.json` | `726abc43f455e8a2f81a1b0c8c4a4c2a9b9d0ad06c563b7eac46249bed2c6ef1` |
| `z4-inventory-main.md` | `843bf7a6e4fc46310ecdfecc88f821328cd2bbdd3d6083726662b9dc364e1dd2` |
| scanner 原件 | `bc249df795e64ddc2cbdf00d40c2c2a76d6c16c5c151c972f8f44cf545448671` |
| 掃描來源集合 | `6908d2a6359885dccb92375210708b79db5b3130b6f09ca1a79029935174fc7b` |
| SSOT 正規化為 LF 的 bytes | `480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd` |

`--ref` 固定被掃描來源；JSON 另外保存執行 checkout 的 `head`。本次 `head` 與 `source_ref` 都是上述完整 SHA。若在新 commit 執行，即使來源集合相同，`head` 欄位也會使 JSON 原件雜湊不同；不得手改報告來強行對齊。要逐位元重現上述原件，須保留同一 scanner bytes，並在 HEAD 為該基底的隔離 checkout 執行。輸出本身沒有把本文的手動分類回填進 `runtime_verified_sites`。

## 9. 後續切片與未完成項目

**S2、S3 均須等第一片的原樣套用、回歸與 Chromium 結果回來後再交 T／P。** 下列是切片計畫，不是已完成或已驗收聲明。

| 切片 | 待做工作與驗收邊界 |
|---|---|
| S1 本片 | 固定 main 靜態盤點、首十個真分支的原生／consumer 測試、中文呈現與使用者對照表；待正式套用、完整 CI、P4924 正式量測與兩片驗收。 |
| S2 產品訊息與來源歸因 | 逐一核對高優先產品入口的 native → bridge → consumer；先補 `V_CUT_PRIORITY` 錯因候選、`NATIVE_INVALID`、`POLICY_RULE_CONFLICT` 與能力／容量變體的獨立觸發。核對 203 同碼群是否同因；每條確認出口提供必要資訊與適用的零寫入／結果未知測試，不能只增加翻譯字典。 |
| S3 生命週期與盤點缺口 | 補來源／歷史／頁面退役、確認未知與 cleanup、確認後呈現失敗等路徑；與在途 PR 分工而不重做已修 owner。另處理 2,093 插值紀錄、9 平台腳本與其餘候選，逐筆區分拒絕、正常空結果、開發工具訊息與傳播點。只有追到真 consumer 並完成動態驗證的出口才能結案。 |

全盤「每個拒絕出口都有觸發、訊息與適用零寫入測試」仍未完成。第一片沒有宣稱使用者已能使用全部診斷改善，也沒有宣稱拒絕後已寫入／卡住的風險在全產品不存在。所有新發現若與公理有落差，先具體回報；不藉本文或後續測試變更尚未核可的條文。
