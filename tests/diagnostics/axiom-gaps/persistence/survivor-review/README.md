# 原存活突變的獨立複查

本組只重用既有測試及其原斷言；沒有新增正式測試、修改產品或改寫公理。
結果入口為 `results.json`。三組原先窄選測試皆綠的突變，在正確執行目標及能觸發差異的既有案例中全部被殺死，不能再據此列為未守住的缺口。

| 條文 | 精確實作突變 | 既有見證 | 真執行結果 | 原綠結果的限制 |
|---|---|---|---|---|
| D6 | `geometry-core/kernel/geometry.c:377`，單環交點配對的 `i += 2` → `i += 4` | `NativeSubdivisionOracle.test_legal_comb_holes_preserve_all_41_visible_segments_across_queries_and_guides` | 0 → assertion 1 → 0；原 41 段變 21 段，binding、grid 及 guide 原斷言皆紅 | 原場景的矩形外環和矩形孔，每個環都只有一對交點；兩個可見段是扣孔後產生，沒有觸發多對交點迴圈。 |
| R13 | `current_geometry.c:8869`，新／舊片段擇一改成一律插入 `keep` | `DatumContract.test_hidden_guide_split_rejects_and_datum_identity_follows_piece` | 0 → assertion 1 → 0；合法新片段 guide 被錯誤拒絕 | 原正例 guide 留在舊片段；原反例在插入前就因無歸屬拒絕。 |
| I19 | `contact_world.c:421`，`WOOD_BOUNDARY_END_PARTIAL` → `WOOD_BOUNDARY_END_ORDINARY` | `ReadingANative.test_eleven_actual_source_controls_fail_named_assertions_then_restore` 的 `partial-admission` | native 0 → `ASSERT:positive-contact-without-new-minimum`／1 → 0 | 原 Python 方法自行編譯原件，未執行注入突變的 bridge；原綠屬執行目標錯配。 |
| I7 | `geometry-core/references.inc:448`，在真 LOCAL guide evaluator 恢復舊的宿主範圍限制 | `DatumContract.test_hidden_and_hole_split_are_one_reference_and_no_material_exemption` | 0 → assertion 1 → 0；合法面外 guide 建立被錯誤拒絕 | D6 的漏段突變不能單獨代替 I7「空可見仍存在」的見證，因此另做直接突變。 |
| R6(e) | `world_validation.c:57`，部分接觸例外的 `continue` → 不執行 | 同一既有 source-control 方法的 `revalidate-partial` | native 0 → `ASSERT:r6e-accepts-partial-without-fullwidth-recheck`／1 → 0 | I19 分類斷言不能單獨代替 R6 重驗義務，因此取該次執行中獨立的既有 source control。 |

`B_GUIDE` 同時選的 `InfiniteGridContract.test_infinite_lines_are_clipped_by_concavity_and_holes_without_renumbering` 在突變下仍綠；其 L 形外環仍沒有同一查詢方向下的多對交點。真正殺手是上述 comb-hole 測試，不能把整個選取範圍都稱作殺手。

## 證據與重現

`bridge/` 與 `i7/` 保存父層 `run_scoped_native.py` 的完整隔離編譯、原件／突變／還原命令和 stdout/stderr；每個結果有實際 binary hash、實作閉包 hash、精確 patch，以及既有測試的 assertion traceback。三階段均沒有 skip、環境 error、崩潰或編譯失敗。還原階段把私有來源還原後重跑原件執行檔，閉包 hash 相同。

`M140-existing-native/` 保存直接執行未修改的 Reading A 方法所得的 11 個控制、33 筆 native 執行及完整編譯命令。測試本身預期每個突變失敗，因此 unittest 外層結果為成功；判讀紅綠應讀各控制的 native 0／1／0，不能把外層成功誤當突變存活。`partial-admission/` 與 `revalidate-partial/` 各另保存原始 subprocess 文字輸出的分檔副本與命令收據。私有原件和 variant 實際檔案都在清理前比對及雜湊；還原是再次執行原 linked 原件，並非對外部 checkout 寫回。此證據只宣稱實際 W 公開原生 API，沒有宣稱 DSL、load 或 rebuild 的可達性。

重跑 bridge 組請先產生 manifest，再指定尚不存在的輸出目錄：

```sh
python3 tests/diagnostics/axiom-gaps/persistence/survivor-review/prepare.py
python3 tests/diagnostics/axiom-gaps/run_scoped_native.py --manifest tests/diagnostics/axiom-gaps/persistence/survivor-review/bridge-definitions.json --out /tmp/survivor-bridge-fresh
python3 tests/diagnostics/axiom-gaps/run_scoped_native.py --manifest tests/diagnostics/axiom-gaps/persistence/survivor-review/i7-definition.json --out /tmp/survivor-i7-fresh
```

`run_reading_a.py` 拒絕覆寫已存在的 `M140-existing-native/`；要重新保存執行，先另行保存舊輸出，再跑該 script。`summarize.py` 只從完成的原始 receipts 產生總表，並查驗原始輸出雜湊及 0／1／0 結果。這組資料不覆寫既有 78 筆正式突變證據。
