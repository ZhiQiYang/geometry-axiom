# 最後盤點：既有測試守備的實際突變證據

本目錄補查 D4、D10b、I17、I25、I33、R19、R20、R22。共七個實作突變，對應八條條文；D10b 與 R22 共同要求負奇數 band 使用相同相位差，所以共用同一次實驗。每次均執行既有測試的原始斷言，結果為 **基準綠 → 突變後斷言紅 → 復原綠**。沒有新增正式測試，也不計入本次補測試的二十條。

這些結果只證明表列子要求與特定突變受到守備，不能推論同一條文的每個子要求都已有測試。這裡沒有把載入失敗、編譯失敗、程序崩潰或跳過測試算成紅燈。

| 條文與實測子要求 | 實作位置（LF 行號） | 精確突變 | 既有測試 | 基準／突變／復原 | 原始紅燈輸出 |
|---|---|---|---|---|---|
| D4：具型別框架來源的宣告座標域須與實際框架一致 | `geometry-core/geometry_kernel/graph.py:95` | 刪除框架值與來源座標域不一致的拒絕條件 | `tests.test_geometry_kernel_graph.KernelGraphTests.test_source_type_context_and_identity_are_checked` | 0／1／0；1 個 assertion failure | [stderr](raw/D4-source-frame-domain/mutant.stderr.log) |
| D10b、R22：負奇數 band 仍須加相位差 | `geometry-core/kernel/grid.c:20` | `row&1` 改成 `row%2==1`，錯把負奇數當偶數 | `tests.test_geo261_native_grid.NativeGrid.test_negative_odd_bands_and_explicit_omission` | 0／1／0；期望 37，實得 0 | [stderr](raw/D10b-R22-negative-odd-band/mutant.stderr.log) |
| I17：刪空間後柱仍存在，但解除空間歸屬 | `current_geometry.c:9618` | 柱的 `space_id = 0` 改成 `space_id = id` | 原 `tests/run_tests.py` 的 `_ax_i17_delete_space.scene` | 0／1／0；應接受的刪除因懸空歸屬被拒絕 | [stdout](scoped-native/I17-detach-column-on-space-delete/mutant.stdout) |
| I25：有限子網格 130 mm 跨度不可近似分成三等份 | `geometry-core/kernel/grid.c:200` | 取消 `(hi-lo)%n` 的拒絕條件 | `test_subgrid_contract.SubgridContract.test_s03_exact_divisions_one_axis_empty_and_64_line_limit` 的 `(3,1)` subtest | 0／1／0；本應無效的候選變為有效，產生 43、86 mm 子線 | [stdout](scoped-native/I25-finite-subgrid-no-rounding/mutant.stdout) |
| I33：體積單元中點使用精確有理數，不可默默取整 | `geometry-core/geometry_kernel/geometry.py:505` | `Fraction(...,2)` 改成整數 `//2` | `tests.test_modeling_runtime.ModelingAcceptance.test_vector_edge_contact_does_not_weld` | 0／1／0；期望 COMPLETE，實得 EMPTY | [stderr](raw/I33-exact-cell-midpoint/mutant.stderr.log) |
| R19：裁切優先序及固定段延伸與長主支的關係 | `geometry-templates/woodworking/native/contacts.c:75` | 取消 `owner_prio >= self->cut_priority` 的拒絕條件 | `tests.test_geo261_wood_contacts.WoodContacts.test_strict_priority_extension_override_and_full_coord_width` | 0／1／0；`priorities` 語義斷言紅 | [stderr](raw/R19-lower-priority-cannot-cut/mutant.stderr.log) |
| R20：全域重驗不得漏掉同宿主已放置角材的成對碰撞比較 | `geometry-templates/woodworking/native/world_validation.c:72` | 共用約束參與者迴圈改成零次迭代 | `tests.test_geo261_wood_world_validation.WoodWorldValidation.test_positive_area_collision_obeys_host_and_placed_membership` | 0／1／0；`ASSERT:validation-positive-collision` | [stderr](raw/R20-shared-member-collision/mutant.stderr.log) |

## 收據與隔離方法

- [results.json](results.json) 保存五個 Python／模組 C harness 突變的命令、條文、唯一替換錨點、實作與突變 SHA-256、原始輸出路徑及三階段結果。Python 實際匯入私有套件副本；C harness 編譯 `NativeBuild` 的私有來源副本。原輸出中的 `LOADED_SOURCE`／`COMPILED_SOURCE` 同時記錄實際使用來源的雜湊。
- [scoped-native/results.json](scoped-native/results.json) 保存 I17、I25 的完整原生收據，使用共用 `run_scoped_native.py` 編譯私有 include 閉包。I17 使用真 core 執行原場景；I25 使用真 bridge 執行原有限子網格測試。收據列出來源閉包、基準與突變二進位 SHA-256、編譯命令及測試回傳結果。`source_patches` 是原碼、突變碼、行號與檔案雜湊的來源。
- [integrity.json](integrity.json) 是對上述既成收據與原始輸出的完整性核對，包含三階段狀態、載入來源雜湊及現行實作未被變更的核對。它不是額外的產品測試。

I17 的既有場景是接受／拒絕 oracle，原測試本來沒有 dump 欄位逐一比對；本次變異使合法刪除被拒絕而被該 oracle 抓住，未將它宣稱成持久化欄位的完整 oracle。I25 跑的是實際有限主格建立子網格路徑，不能與 I25a 的來源規則守門混算。

R19 的 `priorities` 既有 C case 依序檢查直接優先序、延伸段有效優先序、嚴格大小及完整整數寬度。本突變首先破壞延伸段不得切斷同級長主支的判定；這對應 R19(e) 所要求的延伸停靠與長主支不被切斷，並使同一個嚴格優先序守門失效。未將此單例當成 R19(a) 至 (f) 的完整覆蓋。

## 重跑

從 repo 根目錄執行；`GEOMETRY_MODEL_BASE` 須指向用原 `tests/binaries.py` 建立並附有效來源 sidecar 的二進位。收據保留本次實際使用的完整環境與絕對命令。

```sh
python -B tests/diagnostics/axiom-gaps/core/final-audit/run_audit.py
python -B tests/diagnostics/axiom-gaps/run_scoped_native.py \
  --manifest tests/diagnostics/axiom-gaps/core/final-audit/scoped-definitions.json \
  --out /tmp/axiom-final-audit-replay
```

第一個命令可加表列突變 id，只重跑指定實驗；它會重新記錄本目錄對應的原始輸出。第二個命令要求 `--out` 尚不存在，保留每次執行的原始證據。
