# P5191 與 P5341 的來源排除

第 4 線從 #560 的隔離基底審核兩個 canvas 驗收模組。原 CDP 派發器透過 canvas registry 載入這兩個模組，兩個 `exclusions` 保留排除理由、路徑和 LF 雜湊模式。產品來源 374 檔均無兩個模組或共用操作工具的引用。變更的兩個測具共用一個實際打開檢查器的操作，只接受真正命中的指標事件。[來源與入口審核](47092902154/two-canvas-source-pins/audit.json)、[兩個模組與新操作函式的差異](47092902154/two-canvas-source-pins/editor-diff.patch)、[兩個 SHA 的差異](47092902154/two-canvas-source-pins/pins.patch)。

| 檔案 | 原 LF SHA-256 | 新 LF SHA-256 | 單項撤回原文 |
|---|---|---|---|
| P5191 | `9200fcd6fc1555527e6e33f3e05a5a3978ce28b2334828670821419efcdd2868` | `380fa2f15e35026b703baa4d1987b6012e45ee6c0286722725ef601671c95e4b` | [原診斷](47092902154/two-canvas-source-pins/withdraw-P5191.json) |
| P5341 | `dcbc555269c209e06c7d5d4db43b6232a32ee08a5a011fe7464317176d2fa0cf` | `698914402576f1970fbc2fa7264b56f1db50ce2c89b35f8c804cc603f167a44f` | [原診斷](47092902154/two-canvas-source-pins/withdraw-P5341.json) |

原 scanner 上兩個新 SHA 和還原後均得到 374 個來源、864 條相依、零診斷。兩個 SHA 同時換舊時，原工具在 P5191 就退出。兩項個別撤回則各自唯一指向該檔，原文均為 `EXCLUSION_DIGEST: immutable lf digest is absent or mismatched`。[固定](47092902154/two-canvas-source-pins/green.json)、[雙舊首錯](47092902154/two-canvas-source-pins/unchanged-original-pins.json)、[原字節還原](47092902154/two-canvas-source-pins/restored.json)。

兩次早期外部載具停止點已保留。第一次將原 P5191 自有的鍵序誤當成必須等同 serializer 的格式，後續確認實際舊檔和新檔逐位僅 SHA 差異，原 serializer 的兩份輸出也只有 SHA 差異。第二次原 scanner 已指名 P5191，外部載具誤要求它一次列兩項，最終正式以獨立撤回檢查各檔。[首次載具](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47091987394)、[第二次原輸出](47092362861/two-canvas-source-pins/unchanged-original-pins.json)、[最終逐項撤回](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47092902154)。

正式 Architecture evidence 在雙 pin 候選產出 9 份原始輸出及完整 bundle。每份下載 ZIP 均依官方 artifact 的 SHA-256 驗證，收據記錄解壓前的原路徑與各檔雜湊。[正式原件](47091971222/architecture-repo-evidence/bundle/bundle.json)、[兩份官方 ZIP](47091971222/receipt.json)、[撤回 ZIP](47092902154/receipt.json)。
