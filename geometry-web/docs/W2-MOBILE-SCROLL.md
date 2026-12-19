# W2：完整網格的窄螢幕自然捲動（H5）

本車基底為 #533 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`；依序承接 R16（#481）與 D09（#479）。設計來源是 [issue #123 的 W2 設計](https://github.com/ZhiQiYang/geometry-axiom/issues/123#issuecomment-7243310856)。公理層與已鎖定的 U123-H:A 畫布高度不變。

## 產品差異與範圍

390／320 px 的完整網格先顯示滿高預覽，設定接在後面。SVG 的 wheel／touch 仍操作平移縮放；右側既有控制欄 `#igHeightDock` 本來是自己的捲動容器，`overscroll-behavior:contain` 會截斷它到外層 `.ig-layout` 的垂直捲動。

產品片只在既有 `max-width:760px` 規則補 `overscroll-behavior-y:auto`。垂直手勢可沿正常捲動鏈交給外層；水平與桌面 containment、完整畫布高度、DOM 順序及 R16 的實際捲軸頁尾避讓均保留。沒有加新的入口、浮動按鈕、說明或縮小畫布。這是靜態推論與實作候選；實際 Chromium 行為依下一節核對，不能由 CSS 合約測試冒稱已驗。

## 已落檔的裁判

| 裁判 | 範圍 | 本輪結果 |
|---|---|---|
| `tests/test_w2_mobile_scroll_contract.js` | 真產品 CSS 的斷點與 shorthand／longhand 順序；320、390、760 垂直傳遞，761、1400 桌面 containment，水平 containment，原畫布高度與 R16 footer | 三項 Node 先紅後綠 |
| `tests/diagnostics/w2_scroll_withdrawals.py` | 保留裁判、撤回唯一的 mobile y:auto；只認 `W2_MOBILE_VERTICAL_CHAIN` AssertionError，不認 setup／語法／逾時 | 具名 0／1／0 已實跑 |
| `geometry-web/canvas_sections/P5355.js` | 390×844、320×568 × wheel／touch × 教學開／關；另有 1400×900 控制組 | **未在 Chromium 實跑** |
| 既有 P1231、P4541、P4549 | 原工作區、標籤／焦點／頁尾、本面覆寫與冷開裁判 | 原斷言保留；本車 Chromium 仍未驗 |

P5355 透過 CDP `Input.dispatchMouseEvent` 的 `mouseWheel` 與 `Input.dispatchTouchEvent` 的 start／move／end 發出真輸入。首次進入設定前，只讀取 `scrollTop`、目標 rect、裁切、五點命中與 `elementFromPoint`；不用寫入捲動位置、程式 focus、locator 自動捲動或 `scrollIntoView`。名稱欄先由手勢到達，之後才驗 Tab／Shift+Tab 與 DOM 順序，另保存實際 accessibility tree 的控制資訊；這不等於已驗螢幕閱讀器朗讀。

第一個手勢必須命中可見的既有控制欄。控制欄捲出後，仍在滿高預覽旁的完整保留欄繼續垂直捲動，再進到設定本身。該欄沿既有 dock 寬度，不利用細小畫布邊緣，手勢起點若落進 SVG 就拒絕。每次手勢前都重讀真命中結果；若此路徑在 Chromium 不成立，測試會具名紅，不會用焦點導引補過。

模組沿真正表單寫名稱、長度卡與 u/v 映射、對調，兩軸 none／repeat／repeat-panel 的各欄與參數來源、stagger 新增／移除、主向、試擺尺寸／位置／方向／對齊、來源規則、配置 cell／九個 anchor／精確比例、具名頂點與四側擴大。預覽取消與捨棄後逐次比對 native dump；另走新來源與兩種整卡解除引用分支。每一項先通過完整可見與命中裁判才輸入；由使用者按規則／試擺按鈕引起的既有產品自動定位是該按鈕行為，測試不替它呼叫捲動 API。

這個 W2 段聚焦捲動接線與未提交狀態，不把它當成完整存檔／冷開驗收。正式存檔、讀回、原生歷史與跨工作區完整路徑仍由既有段與整車 L4 一起驗。W2 參考設計中的其他工作區 audit、實際朗讀軟體與全部設定的每一種有效／無效組合也未在本輪實跑，沒有因此提高需求帳層級。

## 正式採入

新 Node suite 由 `native_registry.py --init-suite` 產生 pending 宣告，P5355 由 `canvas_registry.js stage-module` 產生 candidate 宣告；架構 test-only exclusion 由正式 manifest serializer 依真檔 SHA 產生。只帶待量測宣告，不採入舊成本、人工 count 或衍生收據。套用端須在最終整車來源跑 Native suite／Canvas section 量測、完整兩片 integration、具名 Chromium 撤回、Mutation／Architecture evidence，再做使用者路徑 L4。
