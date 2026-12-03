# P78 預設網格來源發布

原版與修正版均從正式產品提交建置、探測執行中服務，再以 Chromium 操作。`initial/canvas-1.log` 為列車第一次失敗的官方工作完整紀錄。`grid/` 保存原測試，`widths/` 另保存雙寬原始表單的發布過程，以及原 grid 全測。

| 版本 | 1400 × 900 與 390 × 844 的結果 | 原 grid 完整測試 |
| --- | --- | --- |
| [修前](widths/original/screens/two-widths.json) | 開啟顯示「無限網格」、草稿 0。真點預覽後顯示「目前網格草稿已變更，請重新開啟。」；世界逐字相同 | P78 第 19 項後逾時，退出碼 1 |
| [修後](widths/fixed/screens/two-widths.json) | 真預覽時草稿與世界都未變。按確認才有一個預設來源，沒有邊界、配置或角材 | P78 23 項、完整 grid 357 項均過，退出碼 0 |

逐寬截圖與原生 dump 在對應的 `screens/`。`stdout.log` 保留 P87 對同 ID 重建、edit 與 delete 孤兒的具名拒絕。`original.zip` 保留各官方 artifact 完整位元組。`index.json` 記每份原件的 Actions 來源、封存雜湊及內部每個檔案的 SHA-256。
