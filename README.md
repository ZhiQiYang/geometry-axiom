# H7 合併後的主線走查

受測 main 為 `48c346de9a6057ed8efaf68e07c08f3a44076e01`，含 #546 與 #582。雲端載具 `537a0580e9ccfb5f1709754bc4ca2ee9073c6ff1` 只加入一份唯讀工作流程，實際簽出主線執行。層級 L3，階段二全程仍待驗。

[正式執行 48915991399](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48915991399) · [核對紀錄與六份 ZIP 摘要](verification.json)

每次重讀各寬的 run.json、實際退出碼、開始與結束的 runtime probe 和 manifest 內各檔的大小及 SHA-256。每份 ZIP 核對 GitHub artifact 摘要及 CRC。表內連結可查看單次首錯與原始輸出。

| 執行 | 1400 × 900 | 390 × 844 | 原件 |
| --- | --- | --- | --- |
| normal | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](normal-1400.json) | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](normal-390.json) | [16591670050](16591670050.zip) |
| reviewer-1 | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-1-1400.json) | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-1-390.json) | [16592150188](16592150188.zip) |
| reviewer-2 | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-2-1400.json) | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-2-390.json) | [16590374237](16590374237.zip) |
| reviewer-3 | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-3-1400.json) | [20/41 · `H7_UI_INTERACTION_UNVERIFIED` · exit 3](reviewer-3-390.json) | [16590943398](16590943398.zip) |
| calibration | [2/41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](calibration-1400.json) | [2/41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](calibration-390.json) | [16589319560](16589319560.zip) |

[18 項撤回](withdrawals.json)逐一核實原版、撤回及復原均為 0／1／0，錯誤輸出含指定斷言。[撤回 ZIP](16591410556.zip)

## 判讀

八次正常走查各通過 20／41 步、76 項斷言。到第 21 步「整屋五房一次下角材」時，測具無法確認整屋入口，回報 `H7_UI_INTERACTION_UNVERIFIED`，原始退出碼為 3。其後 20 步未跑，基礎設施錯誤均為 0。

[1400 × 900 的停點](normal-1400-BATCH.png)與[390 × 844 的停點](normal-390-BATCH.png)均在物件畫布選到面 6。兩寬各四輪的停點截圖、最終截圖及測具檔案雜湊，分別與 [#546 合併前的對應資料](https://github.com/ZhiQiYang/geometry-axiom/blob/277400ab472406100d3a50ff8a6e2c037cb8792c/README.md)一致。合併後產品指紋為 `9d689cafdf5807acb9fd07cb59f6499368b6965e56a6698a756aa3347fa61a97`，與原測具已核對的版本不同。這一輪保留「測具未核對」的原始判定，不能當成新的產品缺陷或階段二通過。

4001 mm 校準負控在兩寬均於第 3 步命中 `H7_CALIBRATION_20MM_PER_UNIT`，原始退出碼為 1。這一項刻意改變校準輸入，供檢查判準。V533 的十二項驗收另計。
