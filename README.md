# 採購與來源料單的八項產品撤回

以正式 P5341 的 1400×900 與 390×844 操作為準，固定版本通過 52 個具名斷言。七個撤回各只動一份產品檔案。每次恢復原始 bytes、重啟服務與瀏覽器，再驗完整雙寬。第八項取自同一測具搭配原產品的正式 T，來源導向修正的兩處撤回精確還原該完整原始產品檔。[正式測具](https://github.com/ZhiQiYang/geometry-axiom/blob/f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e/geometry-web/canvas_sections/P5341.js) · [唯讀控制](https://github.com/ZhiQiYang/geometry-axiom/tree/f713a5d2d69fe5d9318055e7ef4d648b2431f028) · [原始執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47474385898/job/145530264674)

| 來源 | 固定提交 | 原始 ZIP 與 SHA-256 |
|---|---|---|
| [正式 T](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473347255) | [`0c5aa0d25f85db070c028e75b83ebb0bbadbf221`](https://github.com/ZhiQiYang/geometry-axiom/commit/0c5aa0d25f85db070c028e75b83ebb0bbadbf221) | [15912488445](archives/15912488445.zip) · `5a67c29f53e097a73a7bf3709a794463353d768ad642e68e56b21a1ac632c125` |
| [正式 P](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473891055) | [`f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e`](https://github.com/ZhiQiYang/geometry-axiom/commit/f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e) | [15912823716](archives/15912823716.zip) · `9720b9d223238e7900b092fb0dc4b2180af3afb8979370cc091514e901564cf6` |
| [七項撤回與逐項復原](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47474385898) | [`f713a5d2d69fe5d9318055e7ef4d648b2431f028`](https://github.com/ZhiQiYang/geometry-axiom/commit/f713a5d2d69fe5d9318055e7ef4d648b2431f028) | [15913501394](archives/15913501394.zip) · `c620ff67b719189eb303a73f05da36e21002491d1d61cbe31808bc04daf9ba5c` |

## 逐項結果

原測具遇到第一個失敗即停止。表內列出撤回後首個失敗和先行通過數。逐項核過原始 stdout 的全部先行斷言與正式 P 的順序相同。每次重啟均檢查應用執行版本與服務實際回傳的產品檔雜湊。

| 撤回 | 首個失敗 | 先行通過 | 復原通過 |
|---|---|---:|---:|
| [bom-name](patches/bom-name.patch) | `V533_BOM_CSV_NAME 1400` | 8 | 52 |
| [row-source](patches/row-source.patch) | `V533_DERIVED_SOURCE_ROWS 1400` | 9 | 52 |
| [left-count](patches/left-count.patch) | `V533_DERIVED_ACTION_NATIVE_COUNT 1400` | 10 | 52 |
| [action-scope](patches/action-scope.patch) | `V533_DERIVED_ACTION_OPENS_SOURCE_SCOPE 1400` | 12 | 52 |
| [purchase-button](patches/purchase-button.patch) | `V533_PURCHASE_BUTTON 1400` | 14 | 52 |
| [purchase-handler](patches/purchase-handler.patch) | `V533_PURCHASE_BUTTON_OPENS_DIALOG 1400` | 15 | 52 |
| [purchase-name](patches/purchase-name.patch) | `V533_PURCHASE_CSV_NAME 1400` | 16 | 52 |
| [result-scroll](patches/result-scroll.patch) | `V533_PURCHASE_RESULT_IN_VIEW_390` | 43 | 52 |

## 證據範圍

桌面先行的七項反證在 1400 的第一個具名失敗停止。自動捲動的撤回先通過整段 1400，再於 390 檢查求解後標題真的位於視口。所有固定與復原版本均跑過雙寬。CSV 兩項核對操作控件的精確名稱。實際下載內容的驗證另見前期 47 項走查。
[逐次原始錯誤、輸入與 SHA-256](verification.json) · [八項定點替換](withdrawals-plan.json) · [原始產品修改與各案來源辨識](source-history.json) · [47 項與下載原件](https://github.com/ZhiQiYang/geometry-axiom/blob/bd1004a6c5349acbbec64748abf362ed8a0f73e8/cutting-integration/README.md)

## 重跑

雲端以控制提交 `f713a5d2d69fe5d9318055e7ef4d648b2431f028` 的工作流程簽出產品 `f586b63c37b5b1d5cd6aa9b0436059e85cbfa29e`、建置原生程式、安裝中文字型，在產品目錄執行 `python3 -Bu ../control/exercise.py`。控制的工作流程與完整來源可從上述固定連結讀取。
