# Z2 不可變比較原件

本目錄保存測試用的舊 oracle 原始 bytes。`manifest.json` 逐檔列出原路徑、完整來源 SHA 或交付補丁的 SHA、bytes、SHA-256；`conformance.verify_sources()` 先驗內容，再載入獨立模組。`repo/` 的目錄形狀保留舊 notch oracle 的相對匯入位置，原碼沒有改 locator、演算法或斷言。

- `repo/geometry-core/framing-template/oracle/framing_oracle.py`：固定 main `f9c911cb17028e1fac633f15a0823f839de00ede` 的政策 A 原件。
- `repo/tests/diagnostics/r03_notch_oracle.py`：PR #477 head `22e4f85d0e076034ee083fb183c6a9f1a708de7a` 的完整診斷原件。
- `repo/tests/diagnostics/r03_retreat_oracle.py`：PR #478 head `233097379ecdb4873fa67939686c3bdcfbf7fe30` 的完整矩形 R-butt／FT02 診斷原件。
- `g/`：工作包 G 的 constructor、checker、fixtures 原件。PR #483 與 #488 的現行 head 已退休其產品內容，因此從原交付 T 補丁保存；兩份交付的這三檔 bytes 完全相同。來源索引、補丁 SHA 與原壓縮包 SHA 均在 manifest。

這些檔案只由 conformance 的對照路徑載入。新的 constructor／checker 不得依賴本目錄。現行 main 政策 A 引擎的使用仍須明示釘住 main 原件 SHA，不得因移植本目錄而解除產品對 oracle 的禁用規則。

`conformance.py` 比較完整 ordered rows，保留 id、kind、位置、方向、來源、優先級、真正板邊及承接 metadata。來源候選的拒絕、舊 checker 的結果與新 checker 的結果分開列出。歷史 short-gap bridge 的綠燈不等於現行 R43 合法，也不代表產品、原生保存或 App 已驗收。
