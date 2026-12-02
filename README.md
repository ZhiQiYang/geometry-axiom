# 第 4 線 18-8 的操作與撤回證據

比較雲端 Chromium 在 1400 × 1000 與 390 × 844 的實際操作。修前為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。D04、D12 修後為 `f3133d8494d9241532557c803cb3e14b44455c9e`。D07、D14 修後為 `835cb33dcf0e0a1f3c25809cd4b17f87de4a4443`，兩個修後提交間的產品目錄差異為空。[產品 PR #559](https://github.com/ZhiQiYang/geometry-axiom/pull/559)

| 缺陷與觀察 | 桌面修前 | 桌面修後 | 手機寬度修前 | 手機寬度修後 |
|---|---|---|---|---|
| D04 按 Delete，角材 10 保留 → 出現確認且確實移除 | [畫面](ui/D04-D12/before/1400/D04-1400-before.png) · [原始資料](ui/D04-D12/before/1400/18-8-1400-before.json) | [畫面](ui/D04-D12/after/1400/D04-1400-after.png) · [原始資料](ui/D04-D12/after/1400/18-8-1400-after.json) | [畫面](ui/D04-D12/before/390/D04-390-before.png) · [原始資料](ui/D04-D12/before/390/18-8-390-before.json) | [畫面](ui/D04-D12/after/390/D04-390-after.png) · [原始資料](ui/D04-D12/after/390/18-8-390-after.json) |
| D12 同面第二次引用同一基準，參考線 [2,3] → [2] | [畫面](ui/D04-D12/before/1400/D12-1400-before.png) · [原始資料](ui/D04-D12/before/1400/18-8-1400-before.json) | [畫面](ui/D04-D12/after/1400/D12-1400-after.png) · [原始資料](ui/D04-D12/after/1400/18-8-1400-after.json) | [畫面](ui/D04-D12/before/390/D12-390-before.png) · [原始資料](ui/D04-D12/before/390/18-8-390-before.json) | [畫面](ui/D04-D12/after/390/D12-390-after.png) · [原始資料](ui/D04-D12/after/390/18-8-390-after.json) |
| D14 關閉全新空白網格再開，出現草稿選擇 → 直接開新網格 | [畫面](ui/D07-D14/before/1400/D14-1400-before.png) · [原始資料](ui/D07-D14/before/1400/18-8-1400-before.json) | [畫面](ui/D07-D14/after/1400/D14-1400-after.png) · [原始資料](ui/D07-D14/after/1400/18-8-1400-after.json) | [畫面](ui/D07-D14/before/390/D14-390-before.png) · [原始資料](ui/D07-D14/before/390/18-8-390-before.json) | [畫面](ui/D07-D14/after/390/D14-390-after.png) · [原始資料](ui/D07-D14/after/390/18-8-390-after.json) |
| D07 重開含模型專案，曾顯示零模型 → 先提示載入，再顯示原模型 | [畫面](ui/D07-D14/before/1400/D07-1400-before.png) · [原始資料](ui/D07-D14/before/1400/18-8-1400-before.json) | [畫面](ui/D07-D14/after/1400/D07-1400-after.png) · [原始資料](ui/D07-D14/after/1400/18-8-1400-after.json) | [畫面](ui/D07-D14/before/390/D07-390-before.png) · [原始資料](ui/D07-D14/before/390/18-8-390-before.json) | [畫面](ui/D07-D14/after/390/D07-390-after.png) · [原始資料](ui/D07-D14/after/390/18-8-390-after.json) |

原始資料保留整次執行的所有列。D07、D14 所在的批次也含較早 D04 的前置失敗。D04 的最終兩寬資料取自上表的 D04 列。D04 核對選取身分、確認視窗及刪除前後的原生世界。D12 核對來自原生狀態的完整參考線身分清單。

## 原交付的獨立驗證

- D04 的原診斷進入面工作區後，撤銷曾點到主畫布隱藏的按鈕。改點面工作區內相同功能的按鈕後，兩寬各七次核對通過，包含取消、確認、Backspace、復原、重做。[舊定位首錯](diagnostics/original/D04.log) · [重驗紀錄](diagnostics/face-workspace/D04.log)
- D12、D14 含重複引用、兩寬各連續 20 次開關空表單，及保留有輸入的草稿。[原診斷](diagnostics/original/D12-D14.log)
- D07 在兩寬各延後一次成功與一次失敗的原生驗證，等待期間皆有可見狀態。[原診斷](diagnostics/original/D07/result.json) · [桌面等待畫面](diagnostics/original/D07/1400.success.pending.png) · [手機寬度等待畫面](diagnostics/original/D07/390.success.pending.png)
- D02 的 P1231 在五種寬度共 754 條斷言通過，零略過、零非預期例外。此為分段執行，全 canvas golden 不在此次量測範圍。[瀏覽器原輸出](diagnostics/D02/P1231.log)

## R22 的確認、復原與重做

| 寬度 | PDF 框選 | PDF 八點人工凹口 | PNG 分隔兩房 |
|---|---|---|---|
| 1400 px | [39/39，原始資料](history/1400/pdf-box/result.json) | [48/48，原始資料](history/1400/pdf-manual/result.json) | [39/39，原始資料](history/1400/png-separation/result.json) |
| 390 px | [39/39，原始資料](history/390/pdf-box/result.json) | [48/48，原始資料](history/390/pdf-manual/result.json) | [39/39，原始資料](history/390/png-separation/result.json) |

每組原始資料保留操作、世界內容、斷言與逐步畫面雜湊。每種寬度及來源各收錄確認、復原、重做三張完整畫面及各階段的提示、核對區與來源卡截圖。

## 具名撤回與來源核對

四項修正各先執行原作者的測試補丁，再套用正式補丁。D12、D14、D04、D07 各有 5、1、1、5 組撤回，每組記錄原綠、指定斷言紅與還原綠。另收錄 R22 三項補測的撤回與還原。TAP 為執行 Node 具名測試的原始輸出。[逐筆 TAP](named-tests) · [上游交付索引](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335683693)

下表連到 GitHub Actions 原始 artifact。清冊分別列出 GitHub 提供的 ZIP 雜湊及本分支逐檔計算的 SHA-256、來源檔名與位元組數。下載透過 gh 解壓，ZIP 雜湊引用平台紀錄。R18 待第 6 線 H5 見證與可達提交。實體手機與合併後 main 需另行驗收。[逐檔清冊](manifest.json)

| 原件 | 1400 px | 390 px |
|---|---|---|
| D04、D12 修前 | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931441736/artifacts/15636671938) | [390 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931441736/artifacts/15636796177) |
| D04、D12 修後 | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931441736/artifacts/15634876673) | [390 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931441736/artifacts/15634886547) |
| D14、D07 修前 | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46919577751/artifacts/15627192969) | [390 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46919577751/artifacts/15628765583) |
| D14、D07 修後 | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46923424020/artifacts/15631219408) | [390 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46923424020/artifacts/15631003199) |
| R22 三來源 | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931006457/artifacts/15636216031) | [390 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46931006457/artifacts/15637010416) |
| D02 的 P1231（同一模組五寬） | [1400 px](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46925695756/artifacts/15634174013) | 同左，含 390 px |
