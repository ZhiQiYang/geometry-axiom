# 從舊兩軸網格檔返回修改（R18）

從 App 的「檔案 → 開啟場景檔」選取既有原生測試使用的 [legacy-two-axis-stagger-direct.scene](inputs/legacy-two-axis-stagger-direct.scene)，在 390×844 與 1400×900 各開一份獨立 Chromium 及私人原生服務。兩寬依序點開舊網格工作區，把 u 軸相位差從 400 改成 500、保留 v 軸 300，按預覽、查看拒絕、返回修改、移除 v 軸相位差並確認。開檔使用瀏覽器真正的檔案選擇器，預覽、返回、修正、確認都經頁面操作。原生觀測使用唯讀查詢並核對產品送出的 HTTP 回應。

原檔的 Git blob 是 `3ed8acc2b324716c1ef9fc403e7cd69a7310382e`。兩版本都載入同一行舊定義，原生回傳真網格 ID 0。顯示用的卡片座標另記。`STAGGER_LEGACY_EDIT` 的判準同時核對位置、原因、修改方式、I24 原文與預設收合的診斷。修前 H5 會拒絕、也支援返回修正，但主訊息未提供該具名說明。修後全數通過。

| 視窗 | 產品 | 通過 | 原退出碼 | 原件 |
|---|---|---:|---:|---|
| 390×844 | 修前 `8e82961a` | 7/8 | 1 | [原始 JSON](evidence/before-390/result.json) · [拒絕畫面](evidence/before-390/screens/03-legacy-refusal.png) · [修正後](evidence/before-390/screens/06-fixed-existing-grid.png) · [原始 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477933382/artifacts/15914936829) |
| 390×844 | 公開 head `83124ee1` | 8/8 | 0 | [原始 JSON](evidence/after-390/result.json) · [拒絕畫面](evidence/after-390/screens/03-legacy-refusal.png) · [修正後](evidence/after-390/screens/06-fixed-existing-grid.png) · [原始 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477933382/artifacts/15915346480) |
| 1400×900 | 修前 `8e82961a` | 7/8 | 1 | [原始 JSON](evidence/before-1400/result.json) · [拒絕畫面](evidence/before-1400/screens/03-legacy-refusal.png) · [修正後](evidence/before-1400/screens/06-fixed-existing-grid.png) · [原始 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477933382/artifacts/15914492122) |
| 1400×900 | 公開 head `83124ee1` | 8/8 | 0 | [原始 JSON](evidence/after-1400/result.json) · [拒絕畫面](evidence/after-1400/screens/03-legacy-refusal.png) · [修正後](evidence/after-1400/screens/06-fixed-existing-grid.png) · [原始 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477933382/artifacts/15915610453) |

原生逐字回應是「I24: 網格系統 0 提交前後都是兩軸錯開，但 u 軸相位差由 400 改成 500。要改請先在同一筆編輯裡移除一軸，再改剩下那軸（D10b）」。拒絕與返回維持原生場景及歷史。移除 v 時有可復原的介面草稿編輯，原生 revision 保持不動。相對於按下預覽前的修正後草稿，預覽保存原狀，確認才讓 revision 與復原歷史各增加一次。同一 ID 的 u 相位差為 500，v 定義不再含 stagger。

第一輪已走到相同原生拒絕、返回及成功提交，但載入完成前讀到空 dump，另把移除 v 的合法草稿歷史算入後續預覽、確認。修正見證的取樣時點後重跑同一批產品與檔案，首輪所有失敗與原數據都留存。[第一輪作業](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477362336) · [四份原始 JSON](first-pass) · [第一輪 ZIP 索引](first-pass-index.json)

覆蓋範圍是兩種桌面 Chromium 視窗、舊檔中網格 0、改 u 後移除 v。正式 H5 基底、合併後真 main、實體手機與使用者驗收仍待驗。此獨立診斷未變動產品。[完整腳本](legacy.cjs) · [作業與 ZIP 雜湊](index.json)
