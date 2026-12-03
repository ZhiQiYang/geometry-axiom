# P73 空白網格與實際輸入的專案草稿

PR #560 首輪 canvas 2/2 的第 51 個 P73 判準，在 1382 × 804 檢查未輸入的新表單時失敗。主動作的 top=746、bottom=788、hit=true、disabled=false，位於 footer，專案保存鈕可按，草稿說明也正確。分項觀察顯示唯一失敗的條件是這時就要求已持久化的 rawForm 姓名。[正式首錯](initial/canvas-shard-2/stdout.log) · [正式收據](initial/canvas-shard-2/manifest.json) · [四版分項讀回](verification.json)

D56、D57 與 R54 將草稿定義為使用者對目標的原始編輯資料。D14 要求初開不寫入，首次實際輸入（含未完成或不合法字串）就保存。#559 修正了以預設表單建立幽靈草稿的行為。P73 先前一直到三個寬度的檢查之後才用鍵盤輸入姓名。[D14 定義與根因](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7335395151)

| 階段 | 首開草稿 | 輸入後 | 原 P73 結果 |
|---|---:|---:|---|
| main 16f64b65（修前產品） | [1](comparison/main/screens/blank-1382.png) | [1](comparison/main/screens/typed-1382.png) | [69/69 通過](comparison/main/original-p73.log) · [條件分項](comparison/main/grid-input.json) |
| #559 f3133d84 | [0](comparison/member/screens/blank-1382.png) | [1](comparison/member/screens/typed-1382.png) | [@1382 判準失敗，exit 1](comparison/member/original-p73.log) · [條件分項](comparison/member/grid-input.json) |
| 整合候選 9ccb02d9 | [0](comparison/candidate/screens/blank-1382.png) | [1](comparison/candidate/screens/typed-1382.png) | [@1382 判準失敗，exit 1](comparison/candidate/original-p73.log) · [條件分項](comparison/candidate/grid-input.json) |
| 修正走查 f59979fc | [0](comparison/fixed/screens/blank-1382.png) | [1](comparison/fixed/screens/typed-1382.png) | [69/69 通過](comparison/fixed/original-p73.log) · [條件分項](comparison/fixed/grid-input.json) |
| 最終 fb5002d7 | [0](final/fixed/screens/blank-1382.png) | [1](final/fixed/screens/typed-1382.png) | [69/69 通過](final/fixed/original-p73.log) · [條件分項](final/fixed/grid-input.json) |
| 最終走查，僅撤回 D14 那一行 | [1](final/withdraw-d14/screens/blank-1382.png) | [1](final/withdraw-d14/screens/typed-1382.png) | [@1382 的 draftsUnchanged 為 false，其餘原條件通過](final/withdraw-d14/original-p73.log) · [撤回差異](final/withdraw-d14/withdrawal.patch) |

兩筆走查提交都僅改 geometry-web/uiux_review_test.js。最終提交在原有的同名判準中同時核對空白表單首屏可見、未寫草稿，以及真實輸入後的原始條件。三寬（1382、900、390）的範圍、命中、可按狀態、草稿內容和可信保存真 ZIP 均通過。P73 含 P73B 維持 69 項。截圖記錄可見介面，持久化狀態另有同版 JSON。

首版完整 canvas 2/2 的 P73 跑完 69 項，原始分段耗時 31250.747072 ms。最終版本完整分片的 P73 也跑完 69 項，耗時 27881.037902 ms。這兩輪的完整分片都停在後段 P128 的完成面編輯器，P73 已通過。[首版分片收據](comparison/fixed-shard/canvas-shard-2/manifest.json) · [最終分片收據](final/fixed-shard/canvas-shard-2/manifest.json) · [最終原始日誌](final/fixed-shard/canvas-shard-2/stdout.log) · [最終雲端走查](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47071120016)

P73 是第 2 片的 legacy 段，登錄規定 69 項、cost=null。官方獨立段測量及匯入器各自拒絕這個 ID。全部 11 個支援單獨量測的段，其模組或 driver 的來源閉包均不含 uiux_review_test.js。分片的實測耗時已記在原始收據。[段登錄與閉包](final/registry/registry.json) · [測量器輸出](final/registry/measurement.log) · [匯入器輸出](final/registry/import-cost.log) · [正式 section workflow](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47070008626)

第 1 輪診斷載具將回報目錄設在系統 TEMP 以外，原 CDP 前置檢查拒絕執行。改用正式 CI 的 /tmp/geometry-integration-feedback 後，完整重跑五格。此頁所列紅綠均取自重跑。[前置檢查紀錄](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47067381905) · [首錯原件雜湊](run-47062531760.json) · [紅綠原件雜湊](run-47068133112.json)
