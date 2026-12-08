# 全集盤點與 H／Python 真突變

本目錄以 `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 為基準。公理內容先做 CRLF→LF；母數為 **228（D78／I84／R66）**。

`clauses.json` 保留逐條全文、正規化行號、既有 native mutant 定義、PR #490 X4-S1 的歷史 source review，以及候選實作／測試。候選連結及歷史 review 不算本次測試覆蓋。`parser_reproduction.py` 與原始輸出重現 main `axiom_matrix.py` 漏掉 8 條；#490 的數字條號母數 225 仍少 3 條 FT1。

## 可重跑實驗

```sh
python -B tests/diagnostics/axiom-gaps/inventory/parser_reproduction.py
python -B tests/diagnostics/axiom-gaps/inventory/run_existing.py \
  --out /tmp/axiom-inventory-replay \
  --model-base /path/to/fresh/model-base \
  --bridge /path/to/fresh/bridge
```

`--only ID ...` 可選單一突變。定義在 `existing_mutations.json`，包括精確來源、唯一錨點、前後文字、測試命令與條文子義。

Runner 從目前 checkout 的 tracked source 複製私人工作目錄，逐案跑原版→突變→復原。產品檔及原有測試不在共享 checkout 被改寫。必要舊 ZIP fixture 從目前 `HEAD` 的指定 git blob 讀到私人目錄；不把 sparse checkout 缺 fixture 當產品失敗。新增回歸測試則按其明示路徑複製。Node TAP／Python unittest 原始 stdout、stderr、機器可讀 assertion 證據全部保留。

只有基準與復原全綠、突變有明確 AssertionError 才標 `killed`。編譯、import、缺 fixture、skip、timeout、未捕捉一般錯誤都標 `blocked`，不算殺死。錨點不唯一標 `invalid`。`raw/setup-blocked-H-DI-FRESH` 保留最初 reporter 相對路徑錯誤的原始輸出，未列入成功證據。

`H-DI-FRESH` 與 `H-DI-ROOTS` 的純 helper 雖會被測試殺死，查明它們沒有產品呼叫點，故標 `exported-helper-only`；不得據此宣稱 D54／D55／I66／R53 活產品路徑受到守護。

`H-MODEL-UPDATE-FRESH` 去掉較早的檢查後，最後的來源檢查仍拒絕；原始紅只因訊息／拒絕時機改變，不算破壞 I76。保留該次輸出、標 `redundant-guard-no-contract-break`。另以 `H-MODEL-UPDATE-REVISION` 在真讀來源路徑遮蔽新 revision，既有測試觀察到原本應拒絕卻完成，才計 I76(e) 的已測子義。這也不代表新載體增刪重排功能已實作。

弱測試範圍的綠也不能單獨宣稱缺口。例如 `P-CANONICAL-VERTICES` 的單一測試不查排序，但擴為 `ModelingAcceptance` 後同一突變會紅；彙總器以同一來源及 old/new 合併，視為已有守備。

## D56／D57 新回歸

`tests/integration/axiom_gaps_drafts.cjs` 的兩個具名測試，以真實 Project.pack／unpack 驗證單份及多份網格草稿原字串。D57 不論草稿順序（regardless of draft order），以 draftId 集合及逐筆身分查值；期望值是測試內的固定字面值，與傳給產品的可變物件分離，不要求字母序或特定陣列順序。

`drafts-results.json` 記錄同一 trim 突變在 4 套既有測試的 33 例保持綠，及每個新增測試各自原版綠／突變 AssertionError 紅／復原綠。原始輸出分別在 `raw/H-GRID-RAW-COMPLETE`、`raw/NEW-D56`、`raw/NEW-D57`。兩條共享同一實作錯誤，沒有把它們宣稱成兩個獨立產品缺陷。

獨立審查指出原 D57 另有 `a-draft`／`z-draft` 的鍵迭代順序斷言，該排序不是公理唯一要求。修正前的完整 source、收據與 raw 已逐位元封存於 [historical-before-key-order-correction](historical-before-key-order-correction/README.md)，不算新缺口或現行守備。現行測試改比 ID 集合，原字串 literal oracle 不變；D56、D57 皆已按修正後的整份測試 SHA 重錄 0→1→0。首次正式 suite 收據只對應舊測試版本，修正版需重新正式量測。

## 全表彙總介面

```sh
python -B tests/diagnostics/axiom-gaps/inventory/refresh_receipts.py
python -B tests/diagnostics/axiom-gaps/inventory/normalize_root_receipts.py
python -B tests/diagnostics/axiom-gaps/inventory/aggregate.py \
  --map tests/diagnostics/axiom-gaps/inventory/coverage-map.json \
  --map tests/diagnostics/axiom-gaps/inventory/root-coverage-map.json
python -B tests/diagnostics/axiom-gaps/inventory/remaining_gaps.py
python -B tests/diagnostics/axiom-gaps/inventory/verify_integrity.py
```

輸出 `coverage.json`、`coverage-summary.json`、`coverage.md`。所有 map 內的路徑相對於 `tests/diagnostics/axiom-gaps`。每個 source id 必須唯一；不讀正式 mutation ledger 或 PR 舊執行結果。

Map schema：

```json
{
  "schema": "axiom-gap-evidence-map/1",
  "receipt_sources": [
    {"id": "native", "path": "native-existing-retry/results.json", "format": "native"},
    {"id": "cutting", "path": "cutting-existing/receipt.json", "format": "cutting"}
  ],
  "links": [
    {
      "clauses": ["I5"],
      "source": "native",
      "mutation": "M01",
      "scope": "端點的接觸判定",
      "implementation": "geometry-core/kernel/geometry.c",
      "line": 123,
      "tests": ["tests/example.scene"],
      "raw": ["native-existing-retry/child-001.stdout"]
    }
  ]
}
```

上例 `line`／測試只是 schema 示意，正式 mapping 必須填已核對位置。可選格式為 `inventory`、`new-tests`（persistence/core 共通 schema）、`native`、`cutting`、`profile`、`normalized`。只有 receipt 自己有明示 `clause` 或 `clauses`，才可用 `auto_links: true`；不從檔案文字或 mutant 描述猜條文。手工 link 的 `implementation`／`line`／`scope`／`tests`／`guards`／`raw` 可補 receipt 缺少的已核對資料，不能覆寫實跑狀態。

`new-tests` 收據要求 `existing_baseline`、`existing_mutant`、`new_baseline`、`new_mutant`、`new_restored` 的 exit code，加上 `named_assertion_red: true`。原始路徑可在每個 phase 用 `directory` 指定；預設為 receipt 同目錄的 mutation id 子目錄。

紅只表示**列出的行為突變**有代表守備，同條其他子要求仍可能有綠缺口。彙總分開列出既有紅、已補綠→紅、剩餘綠、受阻、等價／非產品路徑、無實作與未查證，並保留同條全部觀察。

`normalize_root_receipts.py` 統合官方 native 170 scenes、各次 scoped native、profile、cutting 45、core 最後盤點與 persistence 補充實驗。映射是本輪人工核對的子義；沒有從 mutant 描述推測條文。官方失敗重試的 infrastructure 輸出仍保存，只由後續完整、無基礎設施錯誤的實跑判斷守備。Cutting 的兩個純陣列排序突變、舊 CSV 格式與 history 顯示名稱沒有獨立公理保證，保留實驗但不計條文覆蓋。

`remaining-gaps.md/json` 保留已觀察綠、無實作與尚未查證的不同清單。綠只保證**列明範圍**沒抓到，不宣稱未執行的所有 repo suites 也一定沒守備。較窄範圍綠、較廣範圍同一突變紅時，以已有守備處理。移出本輪的 core 四案及 persistence P12 不因存檔的舊新增測試曾經紅，就被列成目前已補。

`integrity-check.json` 核對 228 條唯一母數、所有非「無實作」條文都有真紅／綠觀察、所有原始輸出與收據路徑存在、20 條共 21 個新增具名測試的現行檔案雜湊符合量測版本，並驗證產品／公理與禁止變動的 `tests/` 頂層檔案相對基底完全未改。

## 原產品缺陷與剩餘殼連通性缺口

```sh
node tests/diagnostics/axiom-gaps/inventory/reproduce_existing_defects.cjs
python -B tests/diagnostics/axiom-gaps/inventory/shell_connected_witness.py
python -B tests/diagnostics/axiom-gaps/inventory/shell_connected_witness.py --mutant
```

`existing-defects.stdout.log` 保存原件 capability 拒絕與真 evidence rebind 路徑：原始圖面觀察保留、新目標狀態回到未核對，但舊目標記號與原採用 timestamp 已完全不在保存值內，沒有歷史欄位。這是 R63 原產品缺陷；沒有新增迎合此行為的測試。D53 原產品執行期 revision 污染持久值的紅燈重現另見 `../persistence/known_d53_revision_defect.cjs`。

`P-SHELL-CONNECTED`／`P-SHELL-CONNECTED-KERNEL` 把 K 的殼連通檢查去掉後，既有 ModelingAcceptance 37 例、KernelGeometryTests 20 例都綠。`shell-connected-*.stdout.log` 另外證明突變不是等價：兩個不相連的封閉 10mm 立方體在原件被 `SHELL_DISCONNECTED` 拒絕，突變卻被當成一個閉殼並得到體積 2000。這是 I27／R25 的剩餘綠缺口，不是原件產品缺陷。
