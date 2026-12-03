# R18 雙軸相位差拒絕的隔離驗收

R18 保留原生 I24 對新提交與舊資料的不同規則，在同一個 H5 呈現器解釋拒絕位置、原因與可行修改。第 6 線主責正式 H5 採入，R18 仍待該產品前置、正式套件成本與完整 CI。[18-8 原索引](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335683693)

## 來源

完整 H5 的 20 片從 #533 指定基底 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf` 逐片重播，每一步的前後 tree 都吻合原索引。再以 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 重播，得到 `589213d5e649798a3149144cd7009bbb4255e72d`，與 18-8 作者獨立記錄相同。指定基底至 main 間的 310 個變更檔案全在證據庫，已按 Git tree 比對整個證據目錄與 main。另一個隔離的 Git index 按原指定順序再套用 18-8 的 11 片，得到作者記錄的 `ddb342daf40c9141ccd3ac5a696b771cef64ba7f`。[20 片的 SHA 與每步 tree](source/verified-steps.json) · [11 片相容重播](source/compatibility.json) · [原 H5 索引](https://github.com/ZhiQiYang/geometry-axiom/issues/123#issuecomment-7322611442) · [原整包見證](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335683272)

受測完整 H5 為 `1ced3f4acea8218f88a61b6e41624db1f9557c74`。R18 加測提交為 `8e82961a48d29661aa2ef04740b31485358070c6`，加修正提交為 `34e29a55270f7805814b29c421d80fe5570d3ee4`。兩者只差原作者 R18 的 `geometry-web/refusal-messages.js` 修改；該檔套用前 7,085 位元組，SHA-256 為 `3c4322b975ce8ec970f67801522868031b6dbaabc42c5adcbb434618d5aa2dd2`。[候選完整識別](source/candidate.json) · [原 T](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335563911) · [原 P](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335564479)

## 具名測試與撤回

| 原入口 | 加測 | 修正後 | 撤回原指名程式碼 | 還原後 |
|---|---|---|---|---|
| Node，8 個案例 | [6 個指定失敗](native/t/t-node.log) | [8/8](native/p/p-node.log) | [6 個同名失敗](native/p/withdraw-node.log) | [8/8](native/p/restore-node.log) |
| 新編原生 bridge，2 個案例 | [2 個指定失敗](native/t/t-native.log) | [2/2](native/p/p-native.log) | [2 個同名失敗](native/p/withdraw-native.log) | [2/2](native/p/restore-native.log) |

新增資料與舊版兩軸資料分別驗證 I24 原文、失敗預覽零寫入、修改後可提交。Node 另驗單層原文包裝與超過 JavaScript 安全整數的原文。撤回後整份呈現器與 H5 前影 SHA-256 相等。[加測逐案結果](native/t/result.json) · [修正與完整撤回逐案結果](native/p/result.json)

## 真 Chromium 操作

原作者走查以新建網格的雙軸相位差觸發 I24。修前桌面在 `B188_R18_BROWSER_1400_READABLE_LOCATION` 轉紅並結束，修後兩寬各 6/6。逐項驗拒絕可讀、返回零寫入、改為單軸後預覽／取消零寫入、確認後復原及重做。舊資料保留與修改的見證來自上述 Node 與原生案例。[修前作者原文](browser/first/before/r18-author.log) · [修後雙寬作者原文](browser/first/after/r18-author.log)

獨立走查直接核對 HTTP 回覆的原生 I24 原文與畫面文字。桌面修前直接顯示核心診斷。修後主要訊息寫出位置、原因及修改方式，展開「診斷細節」仍能讀到同一段原文。[桌面修前](browser/first/before/screens/r18-1400-refusal.png) · [桌面修後](browser/first/after/screens/r18-1400-refusal.png) · [展開診斷](browser/first/after/screens/r18-1400-raw.png) · [原生回覆與畫面](browser/first/after/r18-1400.json)

初次獨立手機截圖在 `#igUStagger` 隱藏時停在輸入前。[修前首錯](browser/first/before/r18-supplement.log) · [修後首錯](browser/first/after/r18-supplement.log)

補走 390 × 844 時，兩版的拒絕預覽都未改動 revision 或歷史。[修前畫面](browser/mobile/before/screens/r18-390-refusal.png) · [修後畫面](browser/mobile/after/screens/r18-390-refusal.png) · [診斷細節](browser/mobile/after/screens/r18-390-raw.png) · [原生回覆與畫面](browser/mobile/after/r18-390.json)

## #559 的正式突變收據

原監督器在 `f239746c22f8adefb103b1efddb245c5630e6e53` 全表通過。在 #559 精確 head `f3133d8494d9241532557c803cb3e14b44455c9e` 以原採入器與守門重驗，152 筆保留、0 筆更新、`strict_exit=0`。二進位原件由原監督器驗證，採入時另核對完整收據。[採入原始結果](mutation/adoption.json) · [核對回執](mutation/mutation-verified.json)

隔離候選、合併後 main 與實體手機各自驗收。本次檔案清冊列有已核對的原始 ZIP 與逐檔雜湊。[逐檔清冊](manifest.json)
