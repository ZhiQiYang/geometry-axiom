# 基礎幾何、具名來源與有限格網：實際突變證據

本目錄保存 `main 16f64b652bf9100c8db1d563dbba5b1c7f42a459` 上的行為突變。
只對隔離的產品模組複本改一處唯一 anchor；工作樹的產品檔、公理、頂層測試與場景完全不改。
條文由 `公理層.md` 直接決定期待值。新測試使用真實 K API 或公開 `build_package`，不是搜尋原始碼文字。

`results.json` 是逐案機器可讀索引：完整 `old`／`new`、LF 行號、來源 SHA-256、head、測試名稱、測試檔 SHA-256、實際子程序命令、退出碼及 stdout／stderr 路徑都在其中。
`raw/<case>/new-baseline.*` 是未突變時的綠，`new-mutant.*` 是同一測試對突變實作的紅，`new-restored.*` 是重新使用原版複本的綠。
紅必須包含該測試名稱與 `AssertionError`，且沒有 import／compile error；編譯錯誤、例外或環境缺件不列為成功殺死。

## 正式新增 7 條測試與條文對照

| 條文 | 實作位置（LF） | 真實突變行為 | 既有基準→突變 | 新測試（省略共同 class 前綴；均綠→紅→綠） |
|---|---|---|---|---|
| D1 | `geometry-core/geometry_kernel/types.py:15` | 下限誤放寬 1 mm，接受 −100,000,001 的框架原點 | 219 項綠→綠 | `test_D1_negative_coordinate_limit_is_inclusive_but_not_expandable` |
| I1 | `geometry-core/geometry_kernel/types.py:190` | 只驗單位軸，漏驗 U×V=N，允許左手框架 | 219 項綠→綠，2 項 skip 另具名補跑 | `test_I1_explicit_frame_rejects_left_handed_unit_axes` |
| D3 | `geometry-core/geometry_kernel/types.py:216` | 將頂點 key 排序，靜默換掉外環與孔環頂點的來源配對 | 219 項綠→綠 | `test_D3_source_vertex_keys_keep_authored_ring_and_hole_order` |
| I11 | `geometry-core/geometry_kernel/types.py:253` | 用向下取整中點，漏掉 1 mm² 的區域內部重疊 | 219 項綠→綠 | `test_I11_one_mm_positive_overlap_is_not_boundary_contact` |
| I2 | `geometry-core/geometry_kernel/types.py:214` | 只驗新孔位於舊孔內，漏掉後宣告的大孔包住先前小孔 | 219 項綠→綠 | `test_I2_nested_holes_are_invalid_in_either_declaration_order` |
| D21 | `geometry-app/geometry_app/model_codec.py:147` | 公開建模包建立路徑接受未知 `purpose`，把非法用途寫入定義 | 219 項綠→綠 | `test_D21_unknown_explicit_shell_purpose_is_invalid` |
| D6b | `geometry-core/kernel/named_values.c:15` | 不存在的短名稱誤綁到現有長名稱的前綴 | 相關 80 項＋完整 170 場景，各綠→綠 | `test_D6b_unknown_name_cannot_bind_to_existing_prefix` |

七案守住非法資料接受或來源身分／幾何靜默變化。
每案都包含合法對照，避免「全部拒絕」也能過測試。

測試檔是：

- `tests/integration/axiom_gaps_core_geometry.py`：5 個純 K 行為測試。
- `tests/integration/axiom_gaps_core_native.py` 及同名 `.c`：1 個公開原生 K 行為測試，沿用既有跨平台 `NativeBuild`。
- `tests/integration/axiom_gaps_core_modeling.py`：1 個公開建模包測試，使用真實 native model-base 解析場景。

## 既有測試 scope 與判讀限制

這裡的「既有突變綠」是**列出的已執行 scope 內仍存活**，不宣稱已跑遍倉庫所有測試，也不把條號文字出現當成行為覆蓋。

Python K／host 的擴大 scope 包含 `test_geometry_kernel_geometry`、`graph`、`session`、`compatibility`、`runtime`、`test_geometry_source_runtime`、`test_geometry_host_sources`、`world`、`test_modeling_runtime`、`test_modeling_degenerate`、`test_section_profile_modeling`。
這包含 frozen wire／mesh 比對、圖依賴、真實 C 場景轉接與退化幾何；正式 model-base 及 bridge 都由原 `tests/binaries.py` 建立與驗證 sidecar，沒有繞過 freshness gate。
既有測試的子程序負控制有其自己的隔離複本；這些子程序不另當成該候選突變的已接線行為證據。實際使用突變的 in-process K／host 模組路徑與 SHA-256 在 stdout 的 `LOADED_SOURCE` 列。
若當時 shared build lock 造成 profile 個別測試 skip，原始 skip 照留，再以正式 fresh binary 具名補跑；補跑收據命名 `existing-*-skips.*`，沒有把 skip 改成 pass。
I1 的第一次具名補跑把已包含 method 的 unittest 名稱重複接上 method，產生 loader error；`existing-mutant-skips-attempt1.*` 原樣保留，不算 mutation kill。修正診斷 runner 後，同兩項以 fresh bridge 補跑為 2 pass、0 error、0 skip。

D6b 的原生相關 scope 是 80 個測試：`test_geo261_native_linear`、`native_document`、`engineering_sources`、`application_closure`、`candidate_product`、`grid_definitions_product`。
待補 D10／D19 的探索原生相關 scope 各 76 個測試：`test_geo261_native_grid`、`native_grid_store`、`native_grid_product`、`wood_grid_cells`、`native_grid_rules`、`wood_grid_application`。
這些 suite 會編譯真實 K 模組、連結其公開 harness 與產品路徑；`COMPILED_SOURCE` 列指出實際編譯的複本與 SHA-256。
直接呼叫本次 API 的既有 C harness 包含 `geo261_linear_harness.c`、`geo261_document_harness.c`、`geo261_engineering_sources_harness.c`、`geo261_application_closure_harness.c`、`geo261_candidate_product_harness.c`、`geo261_grid_key_product_harness.c`、`geo261_grid_harness.c`；並非只選一支 harness。

另外三個 C 突變都由根工作流程，對原封不動的 `tests/run_tests.py` **完整 170 場景 corpus** 實跑。
`AG_D6b`、`AG_D10`、`AG_D19` 都是 baseline 170 pass、mutant 170 pass、零 blocked。
完整命令、baseline／mutant 結果及原始輸出在 [core-native-existing](../core-native-existing/results.json) 與 [commands.json](../core-native-existing/commands.json)。
此補強證據使用 main 的真實 C include 閉包，不用簡化 harness 代替完整場景。

## 未計入缺口的探索

`exploration/` 保留六項探索與原始輸出：

- `R28-nested-path`、`D25-box-face-origins`、`D4-source-domain`：既有測試已用具名 assertion 殺死，不加進缺口數。
- `I33-cell-midpoint`：小 scope 會綠，但擴大後 `ModelingAcceptance.test_vector_edge_contact_does_not_weld` 會紅，故移除原擬新增測試。
- `R29-source-order`：量測 scope 內存活，但公理不唯一指定面來源 id 的數值排序；獨立審查後移除該新測試，不以現行實作反推規範。
- `D24-boundary-volume`：只到初步探索，未挑選、沒有新增測試，也不宣稱完整缺口。

這次正式挑選的測試沒有發現原版產品已違反其測試條文；若有原版違規應列缺陷，不能鬆動期待值。本目錄沒有產品修補。

## 依優先序留待補的 4 條

以下四案的突變確實在已量測既有 scope 存活，仍是缺口。為配合本次整體挑選 20 條，正式 core integration 保留上面的 7 條；這四條沒有留下正式新增測試，也不計入已補數。

| 條文 | 實作位置 | 已觀察缺口 | 已實跑既有 scope |
|---|---|---|---|
| I15 | `geometry-core/geometry_kernel/types.py:304` | 端點合法卻跨度超過 100,000,000 mm 的長方體 | 219 項綠→綠 |
| I26 | `geometry-core/geometry_kernel/geometry.py:153` | 端點與世界頂點合法卻厚度超限的擠出 | 219 項綠→綠 |
| D10 | `geometry-core/kernel/grid.c:125` | 未宣告軸與已宣告零條線的狀態混淆 | 76 項＋170 場景，各綠→綠 |
| D19 | `geometry-core/kernel/grid.c:199` | 誤拒絕容量恰好的 65 份／64 條內線 | 76 項＋170 場景，各綠→綠 |

[deferred/results.json](deferred/results.json) 保存四案定義與證據；`raw/<case>` 的既有與原探索輸出原封保留。
`deferred/source-snapshot/` 保存原 11 案測試與 replay 程式的逐位元組文字快照，`deferred/initial-eleven-results.json` 與 `deferred/initial-raw/` 保留原測試 SHA 與當時綠／紅／綠輸出，供歷史證據追溯。
這些快照是探索資料，不由正式 suite 發現或執行；目前 `results.json` 與 `replay.py` 只列正式 7 案。

## 重跑

先使用原 `tests/binaries.py` 取得 fresh model-base／bridge，再將環境變數指向它們：

```sh
GEOMETRY_MODEL_BASE=/absolute/path/to/model-base \
GEOMETRY_TEST_BRIDGE=/absolute/path/to/bridge \
python -B tests/diagnostics/axiom-gaps/core/replay.py --new-only

GEOMETRY_MODEL_BASE=/absolute/path/to/model-base \
GEOMETRY_TEST_BRIDGE=/absolute/path/to/bridge \
python -B tests/diagnostics/axiom-gaps/core/replay.py --existing
```

可加 `--case D6b-name-prefix` 只跑一案；`--rerun-skipped` 只對已記錄的具名 skip 以目前正式 binary 補跑。
`replay.py` 是診斷工具，不是普通測試 suite 的必要前置；日常 CI 直接執行上述 integration 測試即可。

```sh
python -B -m unittest tests.integration.axiom_gaps_core_geometry -v
python -B -m unittest tests.integration.axiom_gaps_core_native -v
GEOMETRY_MODEL_BASE=/absolute/path/to/model-base \
python -B -m unittest tests.integration.axiom_gaps_core_modeling -v
```
