# #555 正式瀏覽器測試與成本收據

P5341 原本在 1400×900 與 390×844 的真實操作中建立一個來源面，原生確認產生 15 個派生角材，再建立並刪除 1 個直屬角材。新增斷言沿用同一個場景，驗左欄支數、15 列各自的來源與真承載面、兩個 CSV 控制名稱、直達採購按鈕與窄版自動帶入求解結果。[正式測具](https://github.com/ZhiQiYang/geometry-axiom/blob/0c5aa0d25f85db070c028e75b83ebb0bbadbf221/geometry-web/canvas_sections/P5341.js) · [審查原文](https://github.com/ZhiQiYang/geometry-axiom/pull/555#issuecomment-7430638018)

直接範圍確實為 0。舊產品按左欄派生提示後仍維持 0，具名首錯為 `P5341 V533_DERIVED_ACTION_OPENS_SOURCE_SCOPE 1400 ✗ {"scope":"surface","ids":[]}`。修後同一按鈕顯示原生的 15 個來源構件，仍能再選直接範圍。兩寬驗收結果在原測量 stdout；裁切求解成功後，390 使用結果標題的真實中心命中來驗證捲動。原 P89 舊入口與 33 個既有 P5341 成功檢查均已保留。[舊有 47 項冷開及 CSV 原件](https://github.com/ZhiQiYang/geometry-axiom/blob/bd1004a6c5349acbbec64748abf362ed8a0f73e8/cutting-integration/README.md)

| 相位 | 來源 | 原官方執行 | 原始 ZIP 與 SHA-256 |
|---|---|---|---|
| 原產品具名紅 | `0c5aa0d25f85db070c028e75b83ebb0bbadbf221` | [47473347255](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473347255) | [15912488445](archives/15912488445.zip) · `5a67c29f53e097a73a7bf3709a794463353d768ad642e68e56b21a1ac632c125` |
| 修後正式量測 | `f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e` | [47473891055](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473891055) | [15912823716](archives/15912823716.zip) · `9720b9d223238e7900b092fb0dc4b2180af3afb8979370cc091514e901564cf6` |
| 原成本採入與撤回控制 | `f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e` | [47474382233](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47474382233) | [15912509980](archives/15912509980.zip) · `6dde4cf2695558d4ba7cb953d0c9dea22bd39bbfb08981040830639d4e1f6067` |

正式原件實測 52 個斷言，19221.594421 ms；採入提交 [`41438a8d25006e3969932814dd1dfe75561a7d92`](https://github.com/ZhiQiYang/geometry-axiom/commit/41438a8d25006e3969932814dd1dfe75561a7d92)。舊收據仍在歷史路徑。以舊收據驗證新來源及撤回已採入的新收據，原工具均指出 P5341 來源改變；以新收據復原後整份登記表通過。固定原件同時保存於[成本提交明細](cost-final.json)。

## 新增具名守門的實際輸出

```text
P5341 V533_BOM_CSV_NAME 1400 ✓
P5341 V533_DERIVED_SOURCE_ROWS 1400 ✓
P5341 V533_DERIVED_ACTION_NATIVE_COUNT 1400 ✓
P5341 V533_DIRECT_SCOPE_EXCLUDES_DERIVED 1400 ✓
P5341 V533_DERIVED_ACTION_OPENS_SOURCE_SCOPE 1400 ✓
P5341 V533_DIRECT_SCOPE_CAN_BE_RESELECTED 1400 ✓
P5341 V533_PURCHASE_BUTTON 1400 ✓
P5341 V533_PURCHASE_BUTTON_OPENS_DIALOG 1400 ✓
P5341 V533_PURCHASE_CSV_NAME 1400 ✓
P5341 V533_BOM_CSV_NAME 390 ✓
P5341 V533_DERIVED_SOURCE_ROWS 390 ✓
P5341 V533_DERIVED_ACTION_NATIVE_COUNT 390 ✓
P5341 V533_DIRECT_SCOPE_EXCLUDES_DERIVED 390 ✓
P5341 V533_DERIVED_ACTION_OPENS_SOURCE_SCOPE 390 ✓
P5341 V533_DIRECT_SCOPE_CAN_BE_RESELECTED 390 ✓
P5341 V533_PURCHASE_BUTTON 390 ✓
P5341 V533_PURCHASE_BUTTON_OPENS_DIALOG 390 ✓
P5341 V533_PURCHASE_CSV_NAME 390 ✓
P5341 V533_PURCHASE_RESULT_IN_VIEW_390 ✓
```

## 先前測具的原始結果

第一版實測使原產品的派生提示具名轉紅。產品修後，1400 寬度已成功返回 15 列；後續舊捲動方式讓採購按鈕中央停在遮擋處，未能實際按下。正式測具已將這個按鈕捲到中央，再次檢查命中並發送真實指標事件。

- [執行 47472049428](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472049428)，[完整原件](archives/15911354193.zip)，SHA-256 `9721af9a779df1142b9ce5c16ed6bbdea629129cad88cfb39bd21c6815c6237c`。
- [執行 47472681913](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472681913)，[完整原件](archives/15912885991.zip)，SHA-256 `d60673e29549a0423940b8245c4a2f05409a04eafe3b5b2f5b9618fa5040e38a`。

逐項撤回各行為的結果、真實操作及原始輸出已逐一固定。[逐案撤回原件](https://github.com/ZhiQiYang/geometry-axiom/blob/0c3fc7592d9478056c73b8713b5a6db2d910533a/README.md)
