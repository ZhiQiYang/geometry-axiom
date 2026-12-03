# 同一個整合候選的兩個裁切入口

受測產品 `50df9af684a620ff54631c5536d03bfc213508e5`。在 Ubuntu 上以實際 Chromium 操作 1400 × 900 與 390 × 844。舊入口由 PDF 開始，經完成面、鋪排、骨架、角材料單，以「料單檢視 → 裁切與採購…」進入，再另存、冷開。新入口冷開 #547 原始 flow-B 專案，從「構件 → 角材」點「裁切與採購…」按鈕。兩者均編譯、執行這個固定提交。

| 寬度 | PDF 與舊選單 | 新按鈕 | 下載的 CSV |
|---|---|---|---|
| 1400 | [A](run-47062024647/form-main-1400/walk_flow.A-1400.result.json)、[B](run-47062024647/form-main-1400/walk_flow.B-1400.result.json)、[C](run-47062024647/form-main-1400/walk_flow.C-1400.result.json)，共 47 項 | [11 項核對](run-47062024647/bom-1400/result.json)、[顯示 6 支](run-47062024647/bom-1400/screens/10-calculated-result.png) | [舊選單採購裁切表](run-47062024647/form-main-1400/cutting-1400.csv)、[新按鈕採購裁切表](run-47062024647/bom-1400/purchase.csv)、[角材料單](run-47062024647/bom-1400/timber.csv) |
| 390 | [A](run-47062024647/form-main-390/walk_flow.A-390.result.json)、[B](run-47062024647/form-main-390/walk_flow.B-390.result.json)、[C](run-47062024647/form-main-390/walk_flow.C-390.result.json)，共 47 項 | [11 項核對](run-47062024647/bom-390/result.json)、[顯示 6 支](run-47062024647/bom-390/screens/10-calculated-result.png) | [舊選單採購裁切表](run-47062024647/form-main-390/cutting-390.csv)、[新按鈕採購裁切表](run-47062024647/bom-390/purchase.csv)、[角材料單](run-47062024647/bom-390/timber.csv) |

每寬舊選單的 18、24、5 項通過正式七檔中隨附的判定程式。兩寬的採購匯出都記下命中按鈕的可信按下、放開與點擊事件。新入口實際下載兩種 CSV，逐筆核對 15 個角材的 ID、承載面、完成長度及截面，六支原材各自符合鋸縫及餘料長度。每寬兩條路徑的採購表都有 21 筆，相同順序逐欄比對僅 `world_fingerprint` 有別。兩個流程各有自己的專案。[逐寬核對結果](validation.json)

## 首次執行的兩個窄版失敗

舊選單已算出 6 支，走查直接點擊視窗外的匯出鈕而下載逾時。正式 #552 走查 `51f207cc35a79e7abc1d4db5b66b4c9f112db092` 會先捲入視野，核實按下、放開與點擊的目標。新按鈕走查初版直接點工具列，未打開檢查器。修後先以真實橫向滾輪移動工具列並核實命中，再按檢查器。產品維持同一提交。

[舊流程錯誤與六支畫面](run-46940228708/form-main-390/screens/B-390-S8_CUTTING-ERROR.png) · [舊流程原紀錄](run-46940228708/form-main-390/walk_flow.B-390.result.json) · [新入口錯誤畫面](run-46940228708/bom-390/screens/error.png) · [新入口原紀錄](run-46940228708/bom-390/result.json)

兩輪的官方 ZIP 均已按 GitHub artifact digest 驗證，各原件 SHA-256 收藏在收據。此頁記錄合流候選，正式合入 main 後的走查另行記錄。[首輪收據](run-46940228708/receipt.json) · [重驗收據](run-47062024647/receipt.json) · [首次執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46940228708) · [重驗執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47062024647)
