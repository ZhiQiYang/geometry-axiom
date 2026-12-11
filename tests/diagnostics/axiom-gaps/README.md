# 公理測試缺口：本輪實際突變報告

產品基底：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。工作分支：`codex/axiom-test-gaps-20261209`。
本報告以 [公理層.md](../../../公理層.md) 為規範來源；先把 CRLF 正規化為 LF，再逐條辨識 D／I／R。後續測試註冊及報告提交會改變 Git head，逐次實跑的 head 以原始收據為準；產品及公理仍與上述基底逐位元相同。

## 結果與閱讀範圍

全集是 **228 條：D78／I84／R66**。其中 **214 條有本輪實際產品行為突變**，另 **14 條沒有可突變的已完成實作**。沒有把文字命中、歷史測量、未執行或無實作當成測試守備。

| 互斥彙總狀態 | 條文數 | 意義 |
|---|---:|---|
| 既有代表測試紅 | 187 | 列明的產品行為突變已被未修改的既有斷言抓住。 |
| 既有綠 → 新增紅 | 20 | 本輪補上 21 個具名案例；每案原件綠、同一突變紅、還原綠。D59 有兩個案例，仍只算一條。 |
| 仍有已觀察綠子義 | 7 | 明列的既有執行範圍沒有抓住該突變；列入後續清單。 |
| 無實作 | 14 | 新 capability／資料契約沒有已完成的產品路徑，不能假造一個「存活」結果。 |
| 未查證 | 0 | 每條已有本輪行為觀察或具體無實作依據。 |

**這是代表子義的盤點，不是整條全部要求的完備證明。** 同條可以有已受保護的子義及另一個綠缺口；互斥彙總先列剩餘缺口，再列新增守備。紅只證明指定實作修改與指定測試，綠只表示明列範圍存活，不宣稱所有未執行套件都沒有守備。I76／R62 仍有新載體契約未實作，D53／R63 仍有原產品缺陷，不能因別的子義會紅就稱整條完成。

主要索引：

- [228 條對照表](inventory/coverage.md)：條文 → 實作位置 → 真正守備測試 → 結果 → 原始輸出。
- [完整逐條 JSON](inventory/coverage.json) 與 [統計](inventory/coverage-summary.json)：保留同條所有觀察及子義限制。
- [剩餘清單](inventory/remaining-gaps.md)：綠、無實作、既有缺陷分開列出。
- [完整性核對](inventory/integrity-check.json)：核對來源未改、證據路徑、現行新測試雜湊與母數。

## 母數與起點的校正

起點為 [PR #490 X4-S1](https://github.com/ZhiQiYang/geometry-axiom/pull/490) 的三方對照，以及 [geometry-guide/axiom_matrix.py](../../../geometry-guide/axiom_matrix.py)。#490 的資料只作歷史語義候選，不沿用為本輪紅綠證明。

現行 `axiom_matrix.py::parse_clauses` 實際得到 220 條：漏掉粗體的 **I63a、I63b、I63c、R58a、R58b**，以及三條命名條文 **D⟨FT1⟩、I⟨FT1⟩、R⟨FT1⟩**。#490 的數字母數 225 已納入前五條，但仍少三條 FT1，所以本輪母數是 228。

可重跑 [parser_reproduction.py](inventory/parser_reproduction.py)；[原始 stdout](inventory/parser-reproduction.stdout.log) 列出八個缺漏標頭及 LF 行號。[clauses.json](inventory/clauses.json) 保留逐條全文、正規化 hash、候選連結及 #490 歷史 review。正規化公理 SHA-256 為 `480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd`。

## 如何判定紅、綠與無效實驗

每次實驗保存精確 `file/line/old/new`、產品／突變來源雜湊、執行命令、原始 stdout/stderr，以及機器可讀結果。產品修改都在私人來源副本或該子行程的真模組載入位置，沒有改共享產品原件。C 案例實際編譯對應產品來源並核對執行目標；新測試不靠改錯誤訊息或僅搜尋條號取得紅燈。

紅燈需要語義見證：具名 `AssertionError`、原 native oracle 的行為失敗，或既有 native client 的明示 `ASSERT:...`。編譯、語法、import、環境、timeout、skip、崩潰、錨點不唯一和錯 binary 都不當作殺死。受阻及無效的原始嘗試保留供查核。

既有守備可由一個未修改的明確案例證明；缺口則先在相關既有套件實跑。相同來源及 `old/new` 在窄範圍綠、較廣範圍紅時，彙總為已有守備。不同子義不因同條號而相互抵銷。

本輪的既有範圍包括官方 native 170 scenes、指定 native/bridge 語義案例、K/H Python suites、profile、cutting 及真正專案保存／重開路徑；各收據列出實際選取範圍，未宣稱跑了完整 repository native/browser 矩陣。新增 core 的 K／Python 候選逐案跑 219 例；I1 那次兩個因 bridge 建置鎖而 skip 的方法另以新鮮 bridge 重跑 2/2 綠，原 skip 與補跑都保留。D6b 另有 80 例相關 native suite 及 170 scenes 綠；D56／D57 既有範圍是四套 33 例；persistence P01–P05、P06–P08、P09–P11 分別是 120、106、88 例；I66 是全部 18 個 DefinitionImport／IdentityDefinitionImportMerge 方法。

## 本輪新增的 20 條：依錯誤資料風險排序

優先選會錯接來源、接受非法資料、遺失原始輸入或輸出錯誤加工資訊的缺口。其次處理錯誤拒絕；本輪沒有把名額用在只影響顯示的案例。下表同屬首要風險的列序不代表量化損失排序。D59 的 P07 是同條附帶的合法上界拒絕測試，不多算一條。

| 條文 | 原突變會破壞的行為 | 實作位置 | 新案例 |
|---|---|---|---|
| I66 | 同材料 id／version 卻有不同內容時，拒絕把來源 A=27 靜默共用為目標 A=28。 | [geometry-web/definition_import_bridge.inc:305](../../../geometry-web/definition_import_bridge.inc#L305) | [GAP_I66_IMPORT_FINGERPRINT](persistence/import-summary.json) |
| I59 | 同材料 id 的不同版本不能合成同一材料鍵。 | [geometry-templates/woodworking/cutting.js:57](../../../geometry-templates/woodworking/cutting.js#L57) | [P03](persistence/results.json) |
| D62 | 同號 RC 柱與 RC 樑仍是不同 typed identity，不能錯接來源。 | [geometry-web/identity-ledger.js:81](../../../geometry-web/identity-ledger.js#L81) | [P08](persistence/results.json) |
| D3 | 來源頂點鍵須跟著作者的外環／孔洞頂點次序，不能按數值鍵排序後錯配。 | [geometry-core/geometry_kernel/types.py:216](../../../geometry-core/geometry_kernel/types.py#L216) | [D3-vertex-key-order](core/results.json) |
| D6b | 缺少的較短規格名稱不得誤綁到同前綴的另一常數。 | [geometry-core/kernel/named_values.c:15](../../../geometry-core/kernel/named_values.c#L15) | [D6b-name-prefix](core/results.json) |
| D52 | 基準變更不能把已需重新關聯的房間降為只需複核。 | [geometry-web/source-plane.js:209](../../../geometry-web/source-plane.js#L209) | [P09](persistence/results.json) |
| I63 | 同號邊界改動不能把已失去關聯的房間恢復為可信身分。 | [geometry-web/source-plane.js:219](../../../geometry-web/source-plane.js#L219) | [P10](persistence/results.json) |
| D56 | 保存未提交輸入須保留空白、全空白與不完整原字串。 | [geometry-web/feature-attachments.js:277](../../../geometry-web/feature-attachments.js#L277) | [NEW-D56](inventory/drafts-results.json) |
| D57 | 不論草稿順序（regardless of draft order），各 draftId 的原始輸入仍須逐字保留。 | [geometry-web/feature-attachments.js:277](../../../geometry-web/feature-attachments.js#L277) | [NEW-D57](inventory/drafts-results.json) |
| I60 | 實際下刀次數須通過自檢，損壞方案不得匯出。 | [geometry-templates/woodworking/cutting.js:113](../../../geometry-templates/woodworking/cutting.js#L113) | [P04](persistence/results.json) |
| R48 | 可用長度相同的餘料須依 key 決定順序，不能靜默改用另一實物。 | [geometry-templates/woodworking/cutting.js:75](../../../geometry-templates/woodworking/cutting.js#L75) | [P05](persistence/results.json) |
| R51 | 圖頁旋轉須參與 pagePin，不能讓旋轉前後共用錯誤指紋。 | [geometry-web/room-candidate-draft.js:79](../../../geometry-web/room-candidate-draft.js#L79) | [P11](persistence/results.json) |
| D47 | 原材 A/B 截面不得接受三維陣列。 | [geometry-templates/woodworking/cutting.js:25](../../../geometry-templates/woodworking/cutting.js#L25) | [P01](persistence/results.json) |
| D48 | 餘料起端修整不得為負，避免虛增可用長度。 | [geometry-templates/woodworking/cutting.js:31](../../../geometry-templates/woodworking/cutting.js#L31) | [P02](persistence/results.json) |
| D59 | 拒絕大寫存在期區段；另補 uint64 最後一個合法序號不得錯拒的邊界案例。 | [geometry-web/identity-ledger.js:23](../../../geometry-web/identity-ledger.js#L23)<br>[geometry-web/identity-ledger.js:25](../../../geometry-web/identity-ledger.js#L25) | [P06](persistence/results.json)、[P07](persistence/results.json) |
| D1 | −100000001 的非法坐標不得進入 frame；−100000000 邊界仍合法。 | [geometry-core/geometry_kernel/types.py:15](../../../geometry-core/geometry_kernel/types.py#L15) | [D1-negative-limit](core/results.json) |
| I1 | 明示的單位直交軸仍須滿足 U×V=N，拒絕左手框架。 | [geometry-core/geometry_kernel/types.py:190](../../../geometry-core/geometry_kernel/types.py#L190) | [I1-handedness](core/results.json) |
| I2 | 後宣告的大孔不能包住先宣告的小孔，兩種宣告順序都須拒絕。 | [geometry-core/geometry_kernel/types.py:214](../../../geometry-core/geometry_kernel/types.py#L214) | [I2-reverse-nested-holes](core/results.json) |
| I11 | 精確 1 mm² 的正面積交集是實體重疊；相接邊仍合法。 | [geometry-core/geometry_kernel/types.py:253](../../../geometry-core/geometry_kernel/types.py#L253) | [I11-thin-overlap](core/results.json) |
| D21 | 明示但未知的 shell purpose 須以 INVALID／D21／PURPOSE 拒絕。 | [geometry-app/geometry_app/model_codec.py:147](../../../geometry-app/geometry_app/model_codec.py#L147) | [D21-unknown-purpose](core/results.json) |

D56／D57 使用真 `Project.pack`／`unpack`，期望值是與輸入物件分離的固定字面值。兩條共享同一個 trim 實作錯誤，但分別驗單份及多份草稿，不宣稱是兩個獨立產品缺陷。I66 對真 `definition-import-preview` 驗完整拒絕、沒有 token、指名衝突版本及 dump／revision／材料不變。R51 只證明 rotation 納入法定 pagePin 的子義，沒有擴稱整個 freshness 流程都已驗證。

D57 的獨立審查另發現原測試多要求了字母序，這不是公理唯一答案。現行測試改比較 **draftId 集合**，不論草稿陣列順序；逐筆身分及原始字串的固定 literal oracle 不變。修正前的 source／收據／raw 已封存於 [歷史版本](inventory/historical-before-key-order-correction/README.md)，不算現行新增守備，也不是另一個新缺口。下列 D56、D57 三段 raw 已全部重錄於修正後的測試 SHA；原首次正式 suite 量測只能代表舊測試版本，修正版亦已在 [run 48038306835](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48038306835) 重新正式量測成功，並採入該版本原始收據。

### 每個新案例的三段原始輸出

每列均為 **原件 exit 0 → 突變 exit 1 → 還原 exit 0**。stdout 與 stderr 都保留；Python traceback 通常在 stderr。紅燈的具名斷言及當次命令、來源雜湊、既有綠範圍索引，見同列案例的收據。

| 案例／條文 | 新增具名測試 | 原件綠 | 突變紅 | 還原綠 |
|---|---|---|---|---|
| [GAP_I66_IMPORT_FINGERPRINT](persistence/import-summary.json)／I66 | [AxiomGapsImport.test_I66_same_material_version_with_different_content_rejects_entire_import](../../integration/axiom_gaps_import.py) | 0：[stdout](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/baseline.stdout) · [stderr](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/baseline.stderr) | 1：[stdout](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/mutant.stdout) · [stderr](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/mutant.stderr) | 0：[stdout](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/restored.stdout) · [stderr](persistence/import-new/GAP_I66_IMPORT_FINGERPRINT/restored.stderr) |
| [P03](persistence/results.json)／I59 | [GAP_P03](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P03/new-baseline.stdout) · [stderr](persistence/P03/new-baseline.stderr) | 1：[stdout](persistence/P03/new-mutant.stdout) · [stderr](persistence/P03/new-mutant.stderr) | 0：[stdout](persistence/P03/new-restored.stdout) · [stderr](persistence/P03/new-restored.stderr) |
| [P08](persistence/results.json)／D62 | [GAP_P08](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P08/new-baseline.stdout) · [stderr](persistence/P08/new-baseline.stderr) | 1：[stdout](persistence/P08/new-mutant.stdout) · [stderr](persistence/P08/new-mutant.stderr) | 0：[stdout](persistence/P08/new-restored.stdout) · [stderr](persistence/P08/new-restored.stderr) |
| [D3-vertex-key-order](core/results.json)／D3 | [AxiomGapsCoreGeometry.test_D3_source_vertex_keys_keep_authored_ring_and_hole_order](../../integration/axiom_gaps_core_geometry.py) | 0：[stdout](core/raw/D3-vertex-key-order/new-baseline.stdout.log) · [stderr](core/raw/D3-vertex-key-order/new-baseline.stderr.log) | 1：[stdout](core/raw/D3-vertex-key-order/new-mutant.stdout.log) · [stderr](core/raw/D3-vertex-key-order/new-mutant.stderr.log) | 0：[stdout](core/raw/D3-vertex-key-order/new-restored.stdout.log) · [stderr](core/raw/D3-vertex-key-order/new-restored.stderr.log) |
| [D6b-name-prefix](core/results.json)／D6b | [AxiomGapsCoreNative.test_D6b_unknown_name_cannot_bind_to_existing_prefix](../../integration/axiom_gaps_core_native.py) | 0：[stdout](core/raw/D6b-name-prefix/new-baseline.stdout.log) · [stderr](core/raw/D6b-name-prefix/new-baseline.stderr.log) | 1：[stdout](core/raw/D6b-name-prefix/new-mutant.stdout.log) · [stderr](core/raw/D6b-name-prefix/new-mutant.stderr.log) | 0：[stdout](core/raw/D6b-name-prefix/new-restored.stdout.log) · [stderr](core/raw/D6b-name-prefix/new-restored.stderr.log) |
| [P09](persistence/results.json)／D52 | [GAP_P09](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P09/new-baseline.stdout) · [stderr](persistence/P09/new-baseline.stderr) | 1：[stdout](persistence/P09/new-mutant.stdout) · [stderr](persistence/P09/new-mutant.stderr) | 0：[stdout](persistence/P09/new-restored.stdout) · [stderr](persistence/P09/new-restored.stderr) |
| [P10](persistence/results.json)／I63 | [GAP_P10](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P10/new-baseline.stdout) · [stderr](persistence/P10/new-baseline.stderr) | 1：[stdout](persistence/P10/new-mutant.stdout) · [stderr](persistence/P10/new-mutant.stderr) | 0：[stdout](persistence/P10/new-restored.stdout) · [stderr](persistence/P10/new-restored.stderr) |
| [NEW-D56](inventory/drafts-results.json)／D56 | [GAP_D56](../../integration/axiom_gaps_drafts.cjs) | 0：[stdout](inventory/raw/NEW-D56/baseline.stdout.log) · [stderr](inventory/raw/NEW-D56/baseline.stderr.log) | 1：[stdout](inventory/raw/NEW-D56/mutant.stdout.log) · [stderr](inventory/raw/NEW-D56/mutant.stderr.log) | 0：[stdout](inventory/raw/NEW-D56/restored.stdout.log) · [stderr](inventory/raw/NEW-D56/restored.stderr.log) |
| [NEW-D57](inventory/drafts-results.json)／D57 | [GAP_D57](../../integration/axiom_gaps_drafts.cjs) | 0：[stdout](inventory/raw/NEW-D57/baseline.stdout.log) · [stderr](inventory/raw/NEW-D57/baseline.stderr.log) | 1：[stdout](inventory/raw/NEW-D57/mutant.stdout.log) · [stderr](inventory/raw/NEW-D57/mutant.stderr.log) | 0：[stdout](inventory/raw/NEW-D57/restored.stdout.log) · [stderr](inventory/raw/NEW-D57/restored.stderr.log) |
| [P04](persistence/results.json)／I60 | [GAP_P04](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P04/new-baseline.stdout) · [stderr](persistence/P04/new-baseline.stderr) | 1：[stdout](persistence/P04/new-mutant.stdout) · [stderr](persistence/P04/new-mutant.stderr) | 0：[stdout](persistence/P04/new-restored.stdout) · [stderr](persistence/P04/new-restored.stderr) |
| [P05](persistence/results.json)／R48 | [GAP_P05](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P05/new-baseline.stdout) · [stderr](persistence/P05/new-baseline.stderr) | 1：[stdout](persistence/P05/new-mutant.stdout) · [stderr](persistence/P05/new-mutant.stderr) | 0：[stdout](persistence/P05/new-restored.stdout) · [stderr](persistence/P05/new-restored.stderr) |
| [P11](persistence/results.json)／R51 | [GAP_P11](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P11/new-baseline.stdout) · [stderr](persistence/P11/new-baseline.stderr) | 1：[stdout](persistence/P11/new-mutant.stdout) · [stderr](persistence/P11/new-mutant.stderr) | 0：[stdout](persistence/P11/new-restored.stdout) · [stderr](persistence/P11/new-restored.stderr) |
| [P01](persistence/results.json)／D47 | [GAP_P01](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P01/new-baseline.stdout) · [stderr](persistence/P01/new-baseline.stderr) | 1：[stdout](persistence/P01/new-mutant.stdout) · [stderr](persistence/P01/new-mutant.stderr) | 0：[stdout](persistence/P01/new-restored.stdout) · [stderr](persistence/P01/new-restored.stderr) |
| [P02](persistence/results.json)／D48 | [GAP_P02](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P02/new-baseline.stdout) · [stderr](persistence/P02/new-baseline.stderr) | 1：[stdout](persistence/P02/new-mutant.stdout) · [stderr](persistence/P02/new-mutant.stderr) | 0：[stdout](persistence/P02/new-restored.stdout) · [stderr](persistence/P02/new-restored.stderr) |
| [P06](persistence/results.json)／D59 | [GAP_P06](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P06/new-baseline.stdout) · [stderr](persistence/P06/new-baseline.stderr) | 1：[stdout](persistence/P06/new-mutant.stdout) · [stderr](persistence/P06/new-mutant.stderr) | 0：[stdout](persistence/P06/new-restored.stdout) · [stderr](persistence/P06/new-restored.stderr) |
| [P07](persistence/results.json)／D59 | [GAP_P07](../../integration/axiom_gaps_persistence.cjs) | 0：[stdout](persistence/P07/new-baseline.stdout) · [stderr](persistence/P07/new-baseline.stderr) | 1：[stdout](persistence/P07/new-mutant.stdout) · [stderr](persistence/P07/new-mutant.stderr) | 0：[stdout](persistence/P07/new-restored.stdout) · [stderr](persistence/P07/new-restored.stderr) |
| [D1-negative-limit](core/results.json)／D1 | [AxiomGapsCoreGeometry.test_D1_negative_coordinate_limit_is_inclusive_but_not_expandable](../../integration/axiom_gaps_core_geometry.py) | 0：[stdout](core/raw/D1-negative-limit/new-baseline.stdout.log) · [stderr](core/raw/D1-negative-limit/new-baseline.stderr.log) | 1：[stdout](core/raw/D1-negative-limit/new-mutant.stdout.log) · [stderr](core/raw/D1-negative-limit/new-mutant.stderr.log) | 0：[stdout](core/raw/D1-negative-limit/new-restored.stdout.log) · [stderr](core/raw/D1-negative-limit/new-restored.stderr.log) |
| [I1-handedness](core/results.json)／I1 | [AxiomGapsCoreGeometry.test_I1_explicit_frame_rejects_left_handed_unit_axes](../../integration/axiom_gaps_core_geometry.py) | 0：[stdout](core/raw/I1-handedness/new-baseline.stdout.log) · [stderr](core/raw/I1-handedness/new-baseline.stderr.log) | 1：[stdout](core/raw/I1-handedness/new-mutant.stdout.log) · [stderr](core/raw/I1-handedness/new-mutant.stderr.log) | 0：[stdout](core/raw/I1-handedness/new-restored.stdout.log) · [stderr](core/raw/I1-handedness/new-restored.stderr.log) |
| [I2-reverse-nested-holes](core/results.json)／I2 | [AxiomGapsCoreGeometry.test_I2_nested_holes_are_invalid_in_either_declaration_order](../../integration/axiom_gaps_core_geometry.py) | 0：[stdout](core/raw/I2-reverse-nested-holes/new-baseline.stdout.log) · [stderr](core/raw/I2-reverse-nested-holes/new-baseline.stderr.log) | 1：[stdout](core/raw/I2-reverse-nested-holes/new-mutant.stdout.log) · [stderr](core/raw/I2-reverse-nested-holes/new-mutant.stderr.log) | 0：[stdout](core/raw/I2-reverse-nested-holes/new-restored.stdout.log) · [stderr](core/raw/I2-reverse-nested-holes/new-restored.stderr.log) |
| [I11-thin-overlap](core/results.json)／I11 | [AxiomGapsCoreGeometry.test_I11_one_mm_positive_overlap_is_not_boundary_contact](../../integration/axiom_gaps_core_geometry.py) | 0：[stdout](core/raw/I11-thin-overlap/new-baseline.stdout.log) · [stderr](core/raw/I11-thin-overlap/new-baseline.stderr.log) | 1：[stdout](core/raw/I11-thin-overlap/new-mutant.stdout.log) · [stderr](core/raw/I11-thin-overlap/new-mutant.stderr.log) | 0：[stdout](core/raw/I11-thin-overlap/new-restored.stdout.log) · [stderr](core/raw/I11-thin-overlap/new-restored.stderr.log) |
| [D21-unknown-purpose](core/results.json)／D21 | [AxiomGapsCoreModeling.test_D21_unknown_explicit_shell_purpose_is_invalid](../../integration/axiom_gaps_core_modeling.py) | 0：[stdout](core/raw/D21-unknown-purpose/new-baseline.stdout.log) · [stderr](core/raw/D21-unknown-purpose/new-baseline.stderr.log) | 1：[stdout](core/raw/D21-unknown-purpose/new-mutant.stdout.log) · [stderr](core/raw/D21-unknown-purpose/new-mutant.stderr.log) | 0：[stdout](core/raw/D21-unknown-purpose/new-restored.stdout.log) · [stderr](core/raw/D21-unknown-purpose/new-restored.stderr.log) |

共 7 個 integration 源檔、6 個正式 suite 入口，測試位置如下：

- [axiom_gaps_core_geometry.py](../../integration/axiom_gaps_core_geometry.py)：D1、I1、D3、I11、I2。
- [axiom_gaps_core_modeling.py](../../integration/axiom_gaps_core_modeling.py)：D21。
- [axiom_gaps_core_native.py](../../integration/axiom_gaps_core_native.py) 與 [C client](../../integration/axiom_gaps_core_native.c)：D6b。
- [axiom_gaps_persistence.cjs](../../integration/axiom_gaps_persistence.cjs)：P01–P11，共 10 條。
- [axiom_gaps_drafts.cjs](../../integration/axiom_gaps_drafts.cjs)：D56、D57。
- [axiom_gaps_import.py](../../integration/axiom_gaps_import.py)：I66。

## 存活突變的複查：五條沒有留成假缺口

[獨立複查報告](persistence/survivor-review/README.md) 與 [五筆原始結果索引](persistence/survivor-review/results.json) 保留最初綠結果的限制及新證據。

| 條文 | 複查結論 | 實際守備 |
|---|---|---|
| D6 | 原矩形每環只有一對交點，未觸發漏段；同一突變在多對交點的既有案例紅。 | `NativeSubdivisionOracle.test_legal_comb_holes_preserve_all_41_visible_segments_across_queries_and_guides`，41 段變 21 段。 |
| R13 | 原正例把 guide 留在舊片、原反例提前拒絕；既有新片段案例紅。 | `DatumContract.test_hidden_guide_split_rejects_and_datum_identity_follows_piece`，2500 位置的合法新片段 guide 被錯拒。 |
| I19 | 原 M140 選的方法自行編譯原件，沒有執行突變 bridge；該原實驗標 **invalid：wrong executed binary**。 | 既有 `ReadingANative` 的 `partial-admission` 真 source control，native `ASSERT:positive-contact-without-new-minimum`。 |
| I7 | D6 漏段不能代替 I7「空可見仍存在」；另改真 evaluator，恢復禁止的面內範圍限制。 | `DatumContract.test_hidden_and_hole_split_are_one_reference_and_no_material_exemption` 拒絕突變。 |
| R6(e) | 不從 I19 分類測試推定 R6 重驗義務；另取獨立原有 source control。 | `revalidate-partial`，native `ASSERT:r6e-accepts-partial-without-fullwidth-recheck`。 |

Reading A 的既有測試本來就預期各 source mutant 失敗，所以 unittest 外層是綠；紅綠判斷依各控制的真 native **0／1／0**。全部 11 控制、33 次 native 執行及 compile receipts 已保存，沒有把外層成功誤當突變存活。

D19 另經必要複查：原 `grid.c` 的容量 `>`→`>=` 完全相同突變，被既有 `SubgridContract.test_s03_exact_divisions_one_axis_empty_and_64_line_limit` 真有限子格案例殺死，三階段為 0／1／0。原相關 suites 與 170 scenes 的綠仍保留，但 D19 不再列剩餘缺口；見 [複查與原始輸出](core/final-survivor-review/README.md)。

其他排除也保留理由：兩個未被產品呼叫的 definition-import helper、只改拒絕訊息但仍由最後 gate 擋住的 H 更新突變、不由公理唯一要求的陣列排序／CSV／history 顯示名稱。`R14_NATIVE_STAGGER_SCOPE_OPENED` 校正為 I25a 來源規則；I25 另以真正 finite subgrid 的整數等分突變驗證。

## 剩餘七條綠缺口

以下七條來自六類行為缺口，I27 與 R25 共用殼連通性錯誤。實作位置、精確修改、實跑範圍及 raw 全列於 [remaining-gaps.md](inventory/remaining-gaps.md)／[JSON](inventory/remaining-gaps.json)。

| 條文 | 仍存活的錯誤行為 | 已實跑範圍／優先方向 |
|---|---|---|
| D10 | 未指定網格來源卻回成功，而不是 `GEO_GRID_NO_SOURCE`。 | 76 例相關 native suites 與官方 170 scenes；優先避免把來源缺失當空成功。 |
| D⟨FT1⟩ | 明示配方 defaults 被模板內建值覆蓋；語義見證 1000 被保存為 915。 | 既有 50 例綠；靜默保存錯值，應優先處理。 |
| I15 | 兩端坐標都合法，但 box 跨度超過上限仍接受。 | 219 例 K／Python 相關範圍綠；非法幾何接受。 |
| I26 | 合法端點間的 extrusion 厚度超限仍接受。 | 219 例及原單一 bounds 測試綠；不能只靠端點檢查厚度。 |
| I27、R25 | 兩個不連通的封閉體被當作一個閉殼。 | ModelingAcceptance 37 例、KernelGeometryTests 20 例綠；另有原件拒絕／突變接受的直接見證。 |
| I58 | 恰 96 UTF-8 bytes 的合法原材名稱遭拒絕。 | 既有 120 例綠；本輪先選 I66 錯材料共用。 |

core 的 D10／D19／I15／I26 及 persistence P12 原探索新測試已移出正式 integration；舊版本的測試 bytes、當時原始輸出及收據存於各 `deferred/`。其中 D19 已由更合適的既有案例殺死，不再是缺口；其餘可作後續起點。這些舊新增測試**沒有算進本輪 20 條／21 案**，也沒有把目前已移除的方法冒稱可由現行原命令直接重跑。

殼連通性可獨立重現：

```sh
python -B tests/diagnostics/axiom-gaps/inventory/shell_connected_witness.py
python -B tests/diagnostics/axiom-gaps/inventory/shell_connected_witness.py --mutant
```

原件得到 `SHELL_DISCONNECTED`；同一行突變後，兩個分離的 10mm 立方體被接受為一個閉殼、體積 2000。這證明存活突變不等價，並不表示原件已違規。原始輸出為 [原件](inventory/shell-connected-before.stdout.log)、[突變](inventory/shell-connected-mutant.stdout.log)、[還原](inventory/shell-connected-restored.stdout.log)。

## 無實作與已知部分契約

無實作的 14 條是 **D51a、D51b、D51c、D65、D66、D67、I63a、I63b、I63c、I75、I77、R58a、R58b、R61**。現行封閉 capability／attachment 登錄與模型更新欄位集合沒有這些完成契約，不能為了湊突變母數，修改無關 helper 後宣稱已有產品路徑。

[直接重現](inventory/reproduce_existing_defects.cjs) 及 [stdout](inventory/existing-defects.stdout.log) 顯示 `reconstruction-data/1`、`source-reassociation/1`、`model-carrier-edit/1` 沒有被 reader 宣告且被實際 capability 守門拒絕。逐條無實作依據列在 [clauses.json](inventory/clauses.json)，包括 `project-store.js` 封閉 manifest capability、`feature-attachments.js` 封閉 kind/schema 以及 `model_update.py` 的固定 faces-use 數量與欄位。

I76 的紅證據只驗既有更新提交前來源 revision 重驗；R62 只驗完整更新保留同 modelId。新穩定列鍵、載體增刪重排與新見證批次仍未完成，表內不以舊更新紅燈代替新契約。

## 原產品已不符條文：保留缺陷，不把斷言改鬆

### D53／I65：執行期修訂號進入持久值

`room-candidate-draft.js:170–176` 的 `rowFromLive` 將執行期 `row.revision` 寫成 `draftRevision`，`validate` 也強制該欄位存在。保持原始輸入、輪廓、尺寸及狀態不變，只把執行期 revision 由 7 改成 8，序列化值就不同。

重現步驟：

1. 執行 `node --test tests/diagnostics/axiom-gaps/persistence/known_d53_revision_defect.cjs`。
2. `DEFECT_D53` 檢查持久列不含執行期欄位；原件回傳 `draftRevision`，斷言紅。
3. `DEFECT_I65` 比較兩份只差執行期 revision 的列；原件保存值出現 7／8 差異，斷言紅。

[完整重現](persistence/known_d53_revision_defect.cjs)、[原始 stdout](persistence/known-defect.stdout)、[stderr](persistence/known-defect.stderr)。原件結果為 **2 tests／2 assertion failures／0 skips**。這兩個是已知缺陷診斷，沒有放進六個綠基準的新 integration suites，也沒有用 `expectedFailure` 或放寬期待將它們算成已完成。是否在真 App 某條操作路徑因而多記一筆 history，仍是**未確認**；本證據只直接證明 runtime counter 污染持久值。

### R63：重綁後保存附件缺少舊目標核對／採用足跡

`evidence-links.js:292–299` 的真 `rebindLedger` 保留圖面及原始觀察，將目標改成新目標，並把 `humanConfirmation`／`adoption` 清為 null。新目標未核對是正確子義；問題是保存附件沒有保留舊目標記號及採用時點。

重現步驟：

1. 執行 `node tests/diagnostics/axiom-gaps/inventory/reproduce_existing_defects.cjs`。
2. 以合法 v2 evidence link 記錄 parameter 2／field 0、舊 incarnation `…:1`、確認與採用時間。
3. 透過真 controller 改綁 parameter 3／field 0、incarnation `…:2`。
4. 觀察一次寫入、原始觀察仍在、新目標回未核對；但整份保存附件中 `oldMarkExistsAnywhereInSavedAttachment` 與 `oldAdoptionTimeExistsAnywhereInSavedAttachment` 都是 false。

[原始輸出](inventory/existing-defects.stdout.log) 保留所有欄位及結果。這是保存附件的審查足跡缺失，沒有擴稱所有執行期 undo 狀態都已檢查。沒有新增迎合錯誤歷史保存的綠測試；產品沒有修改。

## 來源保護、證據與正式 CI 邊界

[完整性核對](inventory/integrity-check.json) 已確認產品及公理相對基底完全未改；`tests/` 頂層的 `.py`、`.c`、`.scene` 與包含其中的 `run_tests.py` 亦未改。新增測試只在 `tests/integration`，本輪診斷與 raw 只在 `tests/diagnostics/axiom-gaps`；另有六個必要 suite 註冊 JSON、六個正式成本片段及六份官方 CI 收據。

核對涵蓋 **1,593 個 raw 路徑、37 個收據路徑**，以及 7 個現行 integration 源檔的 SHA-256 是否等於綠／紅／還原量測版本。這些只證明本報告資料與源檔一致。

**受保護來源未改，不等於已驗證既有正式突變證據 fresh。** 使用者特別要求避免使 78 筆舊證據過期；78 不是現行全表母數。目前 `mutate.MUTANTS` 有 **152** 個定義，固定 seed 有 **138** 筆。本輪局部實驗沒有改原 ledger、沒有採入或覆寫原正式突變帳，也不代替原工具、完整閉包及 binary 身分驗證。

本輪已嘗試原 freshness 流程，結果為 **受阻**：[完整收據](core/freshness/result.json)。未修改的 `evidence_records.py materialize` 實際執行 **38.608 秒**後以 **−9（SIGKILL）**結束，原因**未確認**；[stdout](core/freshness/materialize.stdout) 與 [stderr](core/freshness/materialize.stderr) 皆保存。沒有產生合法 view，因此 `tests/mutate.py --check` **未執行**，沒有重跑全量突變，也沒有重驗原 binary bytes。固定 seed 及五個受保護工具的執行前後雜湊相同。

依 [MUTATION-EVIDENCE.md](../../MUTATION-EVIDENCE.md)，完整 evidence store 可用時仍須由原入口完成物化與核對，例如：

```sh
python -B .github/scripts/evidence_records.py materialize --root .
python -B tests/mutate.py --check
```

`--check` 本身不重跑突變；若沒有原 binary，只能核對收據與來源，不能據此宣稱 binary bytes 已驗或全量突變已重跑。

### 新增 suites 的正式量測與採入

**六個 suite 的官方量測全部成功，21 案／0 fail／0 skip；六份 stage 已逐位元採入。** 使用未修改的 `native_registry.import_ci_cost` 核對官方 run／job／attempt／checkout、完整 artifact ZIP、來源雜湊及實際計數。成本上界由原匯入器驗證，不以本地秒數或手填的計數代替正式量測。

前五套量測 head 為 `ea3910fe162ea7305a68d7d2a7968860164c8115`；drafts 修正版為 `d5e24534943ae04a370647a373f66474a1088fb7`，檔案 SHA-256 為 `a711ad2a4a017411def4163527f58b9727384058b9a36ab007cf1edcc1a0cd90`。舊 drafts run 48035656010 只代表修正前版本，沒有採入或冒用為現行測試的成本證據。

| suite | 實際通過案例 | 官方 run | 採入原件 |
|---|---:|---|---|
| `py:axiom_gaps_core_geometry` | 5 | [48035432213](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48035432213) | [CI receipt](../../registry-evidence/native/985d004560977fb56dcff022fccefb0057974ae1ece1439bb9fc659495b84030.json) |
| `py:axiom_gaps_core_modeling` | 1 | [48033626631](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48033626631) | [CI receipt](../../registry-evidence/native/d66bdaaaec5e203fe14f4436d4c701a76e621ef9a4a365f01df3a617bf5035b6.json) |
| `py:axiom_gaps_core_native` | 1 | [48033735718](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48033735718) | [CI receipt](../../registry-evidence/native/cb6355e36c68e8673c7437536a9dd4b49c34006e51c877be9e074df667f8ea28.json) |
| `py:axiom_gaps_import` | 1 | [48034842943](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034842943) | [CI receipt](../../registry-evidence/native/5690048f9a0c421528096fe1b9b3fe3a31a9cd6bea4bcdc8ddbd8e8044b5a7d1.json) |
| `node:axiom_gaps_persistence` | 11 | [48035544386](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48035544386) | [CI receipt](../../registry-evidence/native/aa1b9f825838ff68da5810f6c923304be4f2b7c359f432ca048ae576c8fe979b.json) |
| `node:axiom_gaps_drafts` | 2 | [48038306835](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48038306835) | [CI receipt](../../registry-evidence/native/1718ffe76b05f22140e91aac73de3f0c7bbe627798509097d8b209375de06fcf.json) |

採入後以原 `run_all` 選取六個 suite 重跑，結果 **21／21 pass、0 fail、0 skip、exit 0**；[原始輸出](ci/new-suites.stdout.log)、[stderr](ci/new-suites.stderr.log)、[機器收據](ci/new-suites-run.json) 及 [實際命令](ci/new-suites.receipt.json) 全部保存。使用隔離的二進位目錄及原 freshness sidecar；沒有改 runner、二進位檢查或 skip 規則。這是 `--only axiom_gaps` 的明列範圍，不是完整六分片驗收。

原登錄 `check` 也已通過：**364 suites、4 組成本 profiles、六份新 CI 收據線上再驗真、26 份沿可信 base 繼承**；原 canvas contract 與 architecture scanner 一併通過。見 [check 原始輸出](ci/registry-connected.stdout.log) 與 [完整結果](ci/registry-connected-report.json)。匿名 GitHub API 的原 CLI 曾回 HTTP 403，該 [失敗輸出](ci/registry-cli.stderr.log) 保留；成功流程僅以已授權 GitHub 連接器替換網路傳輸，所有原驗證函式、計數、來源、身份及 ZIP bytes 比對不變。job／artifact 由官方 collection endpoint 的完整同 id 物件提供，原 collection 與選取依據保存於 [online-metadata](ci/online-metadata)，不是宣稱取得了原單筆 endpoint 的 HTTP bytes。

原登錄工具的五組 self-test 亦已通過：**22／1／35／19／21，共 98 案，無 skip**。首次缺少歷史 Git 物件的失敗保留；補齊官方歷史 commit／blobs 後，用未修改的原 CLI 重跑成功，見 [原始收據](ci/registry-self-test-with-history.json) 與 [傳輸及缺件說明](ci/README.md)。原六片規劃檢查也確認 364 個 suite 恰好分配一次，見 [規劃結果](ci/six-shard-plan.json)；這不等於六片已實際執行。

[CI 計數與來源索引](ci/official-measurements.json) 保存六個 run、job、artifact、head、source receipt 及採入檔案 hash。正式全 native／browser 矩陣與既有突變 freshness 的結果另列；六個單套量測與上述局部跑不代表它們已通過。

## 重建報告與重跑實驗

從 repository 根目錄重建本輪對照及完整性核對：

```sh
python -B tests/diagnostics/axiom-gaps/inventory/refresh_receipts.py
python -B tests/diagnostics/axiom-gaps/inventory/normalize_root_receipts.py
python -B tests/diagnostics/axiom-gaps/inventory/aggregate.py \
  --map tests/diagnostics/axiom-gaps/inventory/coverage-map.json \
  --map tests/diagnostics/axiom-gaps/inventory/root-coverage-map.json
python -B tests/diagnostics/axiom-gaps/inventory/remaining_gaps.py
python -B tests/diagnostics/axiom-gaps/inventory/verify_integrity.py
```

這些是由已執行收據重新彙總，不會偽裝成再次跑產品。實際突變重跑方法分別在 [inventory](inventory/README.md)、[core](core/README.md)、[persistence](persistence/README.md)、[最後 K/native 盤點](core/final-audit/README.md)、[存活複查](persistence/survivor-review/README.md)。private output 目錄及正式新鮮 model-base／bridge 的要求依各 runner 保留，受阻時須保留原失敗，不能把編譯／skip 改標成殺死。

所有條文紅綠來自這些本輪實驗。#490 的歷史狀態、`axiom_matrix.py` 的文字候選及先前 78 筆帳本，都沒有直接填入本輪紅燈欄。
