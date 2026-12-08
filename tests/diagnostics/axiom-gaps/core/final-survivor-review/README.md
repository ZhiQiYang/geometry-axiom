# D19 存活範圍更正

**D19 這個突變有既有守備，不再列為待補缺口。** 最初的 76 例相關 native suites 與 170 scenes 都綠，只能描述當時執行範圍；原 `test_subgrid_contract` 中的有限子網格容量上界測試，會殺掉同一個突變。

本次沿用 `core/deferred/results.json` 的原修改，沒有替換成較容易殺死的錯誤，也沒有新增或改寫測試：

| 欄位 | 實際內容 |
|---|---|
| 實作 | `geometry-core/kernel/grid.c`，`geo_interval_subdivide` |
| 原句 | `if((size_t)n-1>capacity)return GEO_GRID_CAPACITY;` |
| 突變句 | `if((size_t)n-1>=capacity)return GEO_GRID_CAPACITY;` |
| 既有 oracle | `test_subgrid_contract.SubgridContract.test_s03_exact_divisions_one_axis_empty_and_64_line_limit` |
| 合法輸入 | 有限父格跨度 130 mm，65 等分，產生 64 條內部線 |
| 語義錯誤 | 原本剛好可容納的 64 條線被錯拒，合法子網格候選變成無效 |
| 三階段 | 基準 0／突變 1／復原 0；各跑 1 test；突變為 1 assertion failure，0 errors，0 skips |

使用共用 `run_scoped_native.py` 真正編譯私有來源副本的 bridge。子程序在執行前核對指定二進位 SHA-256；原始 include 閉包及復原閉包相同，測試及原產品原件未改。

- [原生收據索引](native/results.json)：精確 source patch、行號、來源／二進位雜湊、編譯與執行命令。
- [基準 stdout](native/D19-existing-finite-subgrid-64-lines/baseline.stdout)
- [突變 stdout](native/D19-existing-finite-subgrid-64-lines/mutant.stdout)
- [復原 stdout](native/D19-existing-finite-subgrid-64-lines/restored.stdout)
- [重跑定義](definitions.json)

舊窄範圍的綠燈與已移出正式 integration 的探索原件繼續保留於 `core/deferred/`，沒有改寫過去觀察。本次紅燈只證明這一個 D19 容量子要求有守備，不代表整條 D19 全部要求均已完備。

另只讀檢查 D10：`wood_grid_axis_lines_base` 在呼叫 K 的 `geo_finite_sequence` 前，已對 `GEO_GRID_SOURCE_NONE` 獨立拒絕；`test_s02_edge_cells_and_undefined_or_zero_line_axis` 則驗未宣告／零線父軸仍可用外接區間建子格，無法替代 K 的來源狀態 oracle。本次沒有以它虛報 D10 的新執行結果，也沒有因這次 D19 更正而修改 D10 的已觀察範圍。
