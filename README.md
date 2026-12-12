# H7 隔離測具複驗

候選測具 `8e58d9e6b5a0b21505b45d0834ba1fdf9e5e79ab` 用於重新核對整屋入口，與 [main 原始結果](https://github.com/ZhiQiYang/geometry-axiom/blob/dccaaef21451bd966d41599ec86c06089a81709a/README.md) 分列。產品檔案與主線 `48c346de9a6057ed8efaf68e07c08f3a44076e01` 相同。測具及自測在候選分支更動，未採入主線。載具為 `8dbdafeb2d85054820c26debb83eb4338dadfbc0`。

[隔離執行 48917436590](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48917436590) · [核對紀錄與四份 ZIP 摘要](verification.json)

每次重讀各寬的 run.json、實際退出碼、開始與結束的 runtime probe 和 manifest 內各檔的大小及 SHA-256。每份 ZIP 核對 GitHub artifact 摘要及 CRC。表內連結可查看單次首錯與原始輸出。

| 執行 | 1400 × 900 | 390 × 844 | 原件 |
| --- | --- | --- | --- |
| normal | [20/41 · `H7_BATCH_UI` · exit 1](normal-1400.json) | [20/41 · `H7_BATCH_UI` · exit 1](normal-390.json) | [16592555041](16592555041.zip) |
| reviewer-1 | [20/41 · `H7_BATCH_UI` · exit 1](reviewer-1-1400.json) | [20/41 · `H7_BATCH_UI` · exit 1](reviewer-1-390.json) | [16592426824](16592426824.zip) |
| calibration | [2/41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](calibration-1400.json) | [2/41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](calibration-390.json) | [16591748268](16591748268.zip) |

[19 項撤回](withdrawals.json)逐一核實原版、撤回及復原均為 0／1／0，錯誤輸出含指定斷言。[撤回 ZIP](16591561365.zip)

## 判讀

在[原測具上加入自測](https://github.com/ZhiQiYang/geometry-axiom/commit/7685f85c4ac1be628cd074a28ea2e855d45304c7)得到 17 過與 1 項[預期失敗](named-failure.txt)。[候選修正](https://github.com/ZhiQiYang/geometry-axiom/commit/8e58d9e6b5a0b21505b45d0834ba1fdf9e5e79ab)只另認已比對的 9d689caf… 指紋。入口可見時仍須實際點擊。入口存在但隱藏，或指紋未知且無可用入口，仍須報測具未核對。第 19 項撤回移除此版認定，會重現指定失敗。

兩種瀏覽器在 [1400 × 900](normal-1400-BATCH.png) 及 [390 × 844](normal-390-BATCH.png) 均通過前 20 步。第 21 步的當前畫面找不到 `[data-ft-batch-open]`，候選判為 `H7_BATCH_UI`、exit 1。四次的實際產品指紋、已走步驟與停點原圖分別和真 main 對應結果相同。4001 mm 校準負控兩寬都在第 3 步命中指定錯誤。

這些結果只證明走查當下沒有指定入口。整屋勾選、預覽、確認和後續流程仍未驗。候選沒有進 main，原測具的退出碼仍為 3。這次工作沒有驗 V533。
