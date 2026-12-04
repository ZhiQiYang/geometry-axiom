# H4 的 Z3 確認權限回歸

三個 Z3 host 測試第一次轉紅在 **H4-02-P**。該提交要求預覽租約的種類與確認命令相符。H4-01 的共用測具自行取得預設的 `timber-edit` 租約，三個案例卻送出 `framing-template-confirm`。產品拒絕這個組合時，案例還沒執行原本要驗證的過期與租約收尾。第 4 線的第 11 項在這個問題出現之後才接入。[H4-02 正式交付](https://github.com/ZhiQiYang/geometry-axiom/issues/128#issuecomment-7333364722) · [#562 grokbot 原始回報](https://github.com/ZhiQiYang/geometry-axiom/pull/562#issuecomment-7376598408)

## 固定樹重現

每一樹使用原版 `node --test`、相同的三個完整測試名稱及該樹自有測具與產品檔。三個紅點都得到「候選來源與編輯權限不符，請重新預覽。」；工作核對了完整名稱、每個錯誤和實際程序退出碼。[五樹雲端驗證](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47293159053/job/144906184756) · [永久原 TAP 包](original-tap.zip) · [逐樹雜湊與計數](results.json)

| 固定樹 | 退出碼 | 三個具名案例 |
|---|---:|---|
| H4-01-P `9df85944` | 0 | 3 通過 |
| H4-02-T `2a3c1102` | 0 | 3 通過 |
| H4-02-P `5e5f94b7` | 1 | 3 個權限拒絕 |
| H4 最終 `2bc6102e` | 1 | 3 個權限拒絕 |
| #560 與 H4 的隔離父 `43ef9d1d` | 1 | 3 個權限拒絕 |

三個原案例名稱如下。

- `Z3 host transport stale flag overrides native-looking terminal code`
- `Z3 host only native terminal consumption releases after rejected confirmation`
- `Z3 host pre-dispatch stale rejection retains actual lease while confirm capability is revoked`

## 誰提供規則與輸入

H4-01 在測具 `pending()` 直接呼叫無參數的 `beginTimberPreview()`。在 H4-02-T，`beginTimberConfirmation` 只用 token 核已準備的候選。H4-02-P 加入從確認命令解析種類，並把 `kind` 交給 `assertTimberPreviewToken`。測具、VM 及三個案例的 Git blob 在 T 與 P 相同。正式骨架 Session 的 `preview()` 以明確的 `framing-template` 建立租約。[測具第 23 行](https://github.com/ZhiQiYang/geometry-axiom/blob/2bc6102e2dca27b3bdc19879a296296753d6bfed/tests/test_z3_frontend_lifecycle.js#L23) · [H4-02-T 與 P 的變更](https://github.com/ZhiQiYang/geometry-axiom/compare/2a3c1102d1b569f5759d614affc7336a111009ff...5e5f94b79f4ee4a733602f30db9b927f7fbed190) · [正式 Session 建立租約](https://github.com/ZhiQiYang/geometry-axiom/blob/2bc6102e2dca27b3bdc19879a296296753d6bfed/geometry-web/framing-template-session.js#L103)

原 #552 的交付 `51f207cc` 及公開 head `1c081d80`、原 #560 `2642119c`、共同 main `16f64b65` 都沒有登錄這個 Z3 測具。#560 帶進隔離父的 `reference-workspace.js` 差異處理模型載入狀態與呈現。隔離父至 #562 `0a01fc5f` 的九個受查檔案 Git blob 全部相同。在 H4 最終已獨立重現原權限拒絕。[固定來源 Git blob 對帳](source-pins.json) · [第 4 線接縫差異](https://github.com/ZhiQiYang/geometry-axiom/compare/43ef9d1d5374075126d7ee70dc43af2a0adf4ba7...0a01fc5ff019729a2e6ea70a3f33c86f34740e87)

H4 維護方可以讓這組正向測具取得與正式 Session 同類的租約，另外保留跨種類確認必須遭拒、精確 owner／token 與未傳送確認後租約保留的斷言。這份重現只驗三個 host 協定案例，覆蓋範圍為 VM、正式 JS Session 與 ReferenceWorkspace。

## 原件查核

H4-01 原交付的 E 包共 21 段，依原索引逐段驗雜湊、串接並核完整 SHA-256。`delivery/H4-01/final-runs/P-node.stdout` 對三個具名案例皆記通過，與這次固定 H4-01 的結果相符。[H4-01 E 包索引及原命令](https://github.com/ZhiQiYang/geometry-axiom/issues/382#issuecomment-7325164452)

第一次診斷簽出漏帶 fixture 載入的應用模組，在載入時失敗。補齊後第一份三樹原 TAP 已可靠記錄綠、紅、紅；當時的比對器把第一樹也預期為紅而退出。最後工作核對原 ZIP 後沿用這三樹的原 TAP，只新增 H4-02-T、P 兩次執行，五樹結果完全匹配。[原載入失敗](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47292585132) · [首批三樹原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47292786048/artifacts/15821070586) · [五樹原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47293159053/artifacts/15820378743)
