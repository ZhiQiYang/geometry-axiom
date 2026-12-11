# 最後五條：既有原生測試的實際突變盤點

本目錄只新增診斷與原始證據，沒有新增或修改正式 20 條回歸測試，沒有改動產品或既有測試期待。
基底為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`；條文 LF 行、精確原件／突變字串及來源與測試雜湊在 `definitions.json`。

## 實測結果

五筆皆由私有完整來源 include closure 編譯真 bridge，使用原有 Python 方法與原有 assertions。
每筆原件退出碼 0，突變退出碼 1，還原原件後退出碼 0；紅燈均是表列語意斷言，沒有略過、語法、編譯、環境或程序崩潰。

| 條文 | 被改壞的正式路徑 | 原有測試與實際紅燈 | 結果 |
|---|---|---|---|
| D58 | `assembly.c` 從第 2 個相鄰主支對開始列舉，漏掉第一個開間 | `BayRepeat.test_br01_exact_rectangle_native_preview_and_confirm`；`KILLER[br01:all-bays]` 比對到少了兩支 secondary | 0 → assertion 紅 → 0 |
| D64 | `grid_store.c` 求值把明選 `fields[axis]` 改為 `fields[1-axis]` | `GridCardReference.test_CR25_EXPLICIT_REVERSED_MAPPING`；`EXPLICIT_REVERSED_MAPPING`，u 軸應為 −35、−5、25，突變得到 −17、−5、7 | 0 → assertion 紅 → 0 |
| I69 | `assembly.c` 忽略主支只部分涵蓋副支寬度帶的錯誤 | `BayRepeat.test_br08_partial_width_band_is_not_a_bay`；`KILLER[br08:full-width-coverage]`，應拒絕的候選變成有效 | 0 → assertion 紅 → 0 |
| I71 | `identity_ledger.inc` 允許設定目前 World 記號已使用的 epoch | `IdentityLedgerTests.test_epoch_already_in_marks_is_rejected_and_another_epoch_succeeds`；設定同區段回 `ok: true`，原有 `assertFalse` 失敗 | 0 → assertion 紅 → 0 |
| R55 | `assembly.c` 移除新分件身分 tuple 排序 | `BayRepeat.test_br04_new_ids_append_in_primary_then_sorted_tuple_order`；`KILLER[br04:new-order]` 首先在生成身分順序斷言變紅。正式生成器也按同一 `plan->next` 順序新增 World 成員 | 0 → assertion 紅 → 0 |

D58、I69、R55 的替換直接沿用 `tests/bay_repeat_mutations.json` 既有案例，不是依條號文字編造驗證。
D64 是正式卡片來源解析器；I71 是互動設定配號區段的正式 native 路徑。兩者均透過 bridge 的真操作量測，沒有代換產品函式或使用死碼 helper。

`run/results.json` 與各 `run/FINAL_*/result.json` 是執行器產生的收據；`baseline.*`、`mutant.*`、`restored.*` 是原始 subprocess 輸出。
I69 的 assertion 訊息很長，結構化 failure detail 只有尾段；完整 `mutant.stdout`／`mutant.stderr` 保留 `AssertionError` 與具名 killer，沒有把截短摘要當成完整 raw。
`verification.json` 另核對了目前產品、原有測試、共用 fixtures 以及每個 raw stream 的 SHA256，確認還原 closure 與原件一致，突變 binary 與原件不同。

範圍只限表列既有方法及具體子句，不宣稱每條全文、其他輸入或全倉庫測試已完整覆蓋。
這是補充診斷，使用 `-O0 -pipe` 編譯；不修改或冒充原有 78 筆正式突變帳。還原階段先還原來源並重跑同一未突變 binary，再核對 closure 已回復。

## 重跑

```sh
python3 tests/diagnostics/axiom-gaps/persistence/final-audit/prepare.py
python3 tests/diagnostics/axiom-gaps/run_scoped_native.py --manifest tests/diagnostics/axiom-gaps/persistence/final-audit/definitions.json --out /tmp/axiom-final-audit-replay
```

`--out` 必須尚未存在。準備腳本只核對錨點與原有測試方法，第二個命令才產生實際紅綠判決。
