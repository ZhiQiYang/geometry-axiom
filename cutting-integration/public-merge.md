# #560 公開合併測試提交的完成面與採購路徑

GitHub PR head `17213e6a65d978ffbd9158d5b558ed8c61d76215` 與公開合併測試提交 `9f5409e7f4c2d59aa5d9dbf3c6fdfa31a44757a6` 的 Git tree 都是 `6bdd9d6dd52c0105878100f9fb883b212d286eab`。合併測試提交的雙親為 main `16f64b65` 及該 PR head。本輪使用合併測試提交，實際建置、啟動及核對來源。正式合併進 main 後的走查另行執行。

從 PDF 起始的流程在兩寬各 47/47。#552 的六個具名檢查分別驗證從面放置回推完成面框架、材料設定回到完成面表單、參數門檻回到原草稿、教學卡不遮住參數按鈕、在面內從檔案選單保存，以及冷開後由面卡按鈕進入。六項在兩寬均通過，全部 47 個名稱與結果也與先前整合候選相同。[兩寬逐項結果](public-merge.json)

| 畫面 | PDF → 舊選單 | 新按鈕 | 下載的 CSV |
|---|---|---|---|
| 1400 | [A](run-47073534864/form-main-1400/walk_flow.A-1400.result.json)、[B](run-47073534864/form-main-1400/walk_flow.B-1400.result.json)、[C](run-47073534864/form-main-1400/walk_flow.C-1400.result.json) | [11/11](run-47073534864/bom-1400/result.json) · [計算後畫面](run-47073534864/bom-1400/screens/10-calculated-result.png) | [舊選單採購表](run-47073534864/form-main-1400/cutting-1400.csv)、[新按鈕採購表](run-47073534864/bom-1400/purchase.csv)、[角材料單](run-47073534864/bom-1400/timber.csv) |
| 390 | [A](run-47073534864/form-main-390/walk_flow.A-390.result.json)、[B](run-47073534864/form-main-390/walk_flow.B-390.result.json)、[C](run-47073534864/form-main-390/walk_flow.C-390.result.json) | [11/11](run-47073534864/bom-390/result.json) · [計算後畫面](run-47073534864/bom-390/screens/10-calculated-result.png) | [舊選單採購表](run-47073534864/form-main-390/cutting-390.csv)、[新按鈕採購表](run-47073534864/bom-390/purchase.csv)、[角材料單](run-47073534864/bom-390/timber.csv) |

兩寬皆得到 15 支成品、採購 6 支原材。各寬兩條路徑的採購表按原列順序比對 21 列，成品身分、截面、尺寸、鋸縫和餘料等欄位相同；專案指紋的差異詳列於逐項結果。前輪 50df9af 與本輪 9f5409e 的 PDF 路徑也按此規則逐列核對。

[原始雲端執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47073534864) · [官方 ZIP 雜湊與各檔收據](run-47073534864/receipt.json) · [前次四格及初次失敗原件](README.md)
