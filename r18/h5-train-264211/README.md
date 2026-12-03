# R18 接回正式 H5 前的三方路徑核對

比對固定 main `16f64b65`、第 4 線 #560 `2642119c`、依原 20 片產生的 H5 見證 `1ced3f4a`，以及 R18 草稿 #561 `ed97478b`。H5 與 R18 的原始聯合重播、具名測試及兩寬結果沿用先前封存的原件。[完整提交與 Git blob 對照](paths.json) · [H5 唯一交付索引](https://github.com/ZhiQiYang/geometry-axiom/issues/123#issuecomment-7322611442) · [R18 原先的雙寬與依賴見證](https://github.com/ZhiQiYang/geometry-axiom/blob/0cb61dd5f357b375dae0b14b7da27dfd2466f236/r18/README.md) · [相依草稿 #561](https://github.com/ZhiQiYang/geometry-axiom/pull/561)

## H5 上游

H5 相對固定 main 改動 142 個路徑，其中 13 個和 #560 在同一份檔案有改動。對每個路徑取三份原 Git blob，核對 ID，然後在隔離目錄以 `git merge-file -p --diff3` 比對。11 個檔案的文字可自動合成，其餘兩個檔案各有兩個衝突區塊。[13 個路徑與三份原 Git blob](paths.json)

| 檔案 | 文字衝突 |
|---|---|
| `geometry-web/panel-fill-workspace.js` | 在同一位置，#560 加入原生 frame 複製至草稿，H5 加入 `refusalPresentation`。另一區塊同時改到拒絕顯示與放棄後返回表單的預覽操作。[兩個三方區塊](panel-fill-workspace.diff3.txt) |
| `tests/test_unittest_runner.py` | 兩側都處理歷史 321 套件的成本範圍。#560 已有 R396 的固定舊套件及新收據判準，H5 在舊段落接入自己的套件。兩處要由 H5 正式整合時保留雙方判準。[兩個三方區塊](test_unittest_runner.diff3.txt) |

另外 11 個路徑為 `BACKLOG.md`、`geometry-web/app.css`、`app.js`、`docs/DOM-CONTRACT.md`、`engineering-workspace.js`、`grid-system-workspace.js`、`index.html`、`panel-fill-adapter.js`、`reference-ui.js`、`space-workspace.js`、`workspace-height.css`。後十個檔案均在 `geometry-web/` 下。這份逐檔檢查沒有執行合流後的產品。

## R18 自身

原 T/P 的六個路徑與 #560 改動交集為零。加上正式量測採入後的十個路徑，交集也為零。表中對每一條都列出 main、#560、H5 見證、#561 的 Git blob，`null` 表示該樹沒有此路徑。R18 的產品修改只在 `geometry-web/refusal-messages.js`，為新建及編輯舊網格的原生 I24 診斷分別加入 `STAGGER_TWO_AXES`、`STAGGER_LEGACY_EDIT`。H5 把 presenter 掛入頁面，並在 `reference-ui.js` 使用 `explain`、`primary` 顯示拒絕及原文。[十個路徑的四方對照](paths.json) · [原 R18 產品修改](https://github.com/ZhiQiYang/geometry-axiom/commit/34e29a55270f7805814b29c421d80fe5570d3ee4)

待第 6 線正式 H5 可用，以其正式提交核對 presenter 的原前影（7,085 bytes，SHA-256 `3c4322b975ce8ec970f67801522868031b6dbaabc42c5adcbb434618d5aa2dd2`），確認頁面仍載入 presenter，拒絕詳情仍保留原生訊息。接回原 T/P 與量測後，核對正式基底至 R18 的十條差異，再驗兩個 suite 及 1400／390 操作。本件維持 L2，正式 H5 與真 main 待驗。[原量測與目前基底](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7372178583)
