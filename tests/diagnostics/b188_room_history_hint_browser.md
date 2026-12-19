# B188 R22：真 Chromium 重走路徑（未執行）

main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 已含 PR #441 的提示修正。
本次不另造產品修補；`test_b188_room_history_hint.js` 只補目前 main 的組件回歸。
它不能代表原生幾何、PDF/影像辨識或瀏覽器結果。

## 執行環境

對同一 checkout 新編 bridge，使用自己建立的新 service、新專案與全新 Chromium
profile。先由 `geometry-web/runtime_version.py --probe PORT` 確認 `fresh:true`。
以下三條路徑分別在 **1400 × 1000** 及 **390 × 844** viewport 執行，共六組。
窄版使用正式側欄切換按鈕；畫布點選、文字輸入、確認、復原、重做均由真實輸入操作。

## 三條獨立操作路徑

使用 `tests/room_outline_fixture.js` 的公開 PDF/PNG fixtures 及
`geometry-web/room_outline_test.js` 現有 P79 所列尺寸與預期頂點。

1. **PDF 框選**：匯入 PDF → 選頁 → 依已知尺寸校準 → 顯示取景範圍 →
   框選目標房間 → 逐邊核對 → 勾選已核對 → 確認替換外環。
2. **PDF 八點凹口**：獨立新專案 → 相同來源與校準 → 取得 PDF 候選 →
   在「局部補點／凹口與頂點修正」輸入八點凹口 → 更新候選頂點 →
   核對各邊 → 勾選已核對 → 確認替換外環。
3. **PNG 分隔**：獨立新專案 → 匯入 PNG → 校準 → 用正式水平／垂直分隔工具
   切開連通房間 → 點目標房間取得單房候選 → 核對各邊 → 確認替換外環。

## 每組都必須核對

每一步留完整 `dump`、原生外環頂點、畫面截圖與實際 runtime fingerprint。
geometry 與 receipt 可唯讀採樣；不直接改 `message`、receipt、DOM 或 World 來製造結果。

| 步驟 | 原生外環 | `[data-reconstruction-state]` | 可見 `#refRoomStatus` |
|---|---|---|---|
| 確認前 | 原矩形；候選未寫入 World | `candidate` | 候選仍待核對 |
| 確認後 | 逐點等於該案例的獨立預期外環 | `confirmed` | 已確認來源輪廓 |
| 真 Ctrl+Z／復原按鈕後 | 與確認前原生 `dump` 完全相同 | `unreviewed` | 尚未核對來源輪廓 |
| 真 Ctrl+Y／重做按鈕後 | 逐點等於該案例的獨立預期外環 | `confirmed` | 已確認來源輪廓 |

歷史操作的完成條件必須同時等到 `!oc.busy`、`!ReferenceWorkspace.busy`、
無 history group、原面工作區仍存在，且 badge 已重新渲染。
不能僅因 receipt 先更新就立刻送下一個歷史按鍵。

現有 P79 以 `GEOMETRY_ROOM_OUTLINE_ONLY=1 node geometry-web/cdp_test.js`
執行，但其中 setup 固定 1440 × 1000；該現有命令不能冒充本文件兩個 viewport
都已跑過。此次 **六組均未跑**，也未重新認證 #441 留存的歷史 L3。
