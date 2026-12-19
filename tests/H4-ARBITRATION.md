# H4 仲裁基底

本片對應 issue #535 的 H4，基底為 #533
`1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`。
產品驗收依 `公理層.md` I8／I8a；本片沒有修改條文。
此為實作候選，未合併、未在 Chromium 實跑，不能據此提升需求層級為 L4。

## 來源與合流

| 來源 | 固定身分 | 本片取用 |
|---|---|---|
| #516，取代 #498 | `5c0e2a83b7413bed33f568e0dfcc7f6052081969` | Y3 typed arbitration、L498／L516 修正、Z3 測試 |
| T9 | #516 留言 7277181065 | 回收命令、Web Lock 守門與回歸；按 #533 mode API 遷移測具 |
| Y7 | #522 `b5b30c9fb129a2599aa659852fa643d79f0225b2`、#500 property driver | 固定產生器、四種子及 owner-cancel 裁判遷移；未夾入 H6 I/O-failure suite |
| #533 | 上述基底 | 完整 `(id,version)` 路由、`framing-beam`、正式鋪排沿用與料單入口 |

Session 保留 #533 的 `validBeamCandidate`、版本 profile 及既有鋪排身份核對。
Workspace 保留三種明列 mode，加入退役清理與預覽前後的同一意圖核對。
沒有從 #515 的舊相依包覆蓋共用檔。

## 仲裁與回收

Y3 規則 5 保持：成功的新 soft preview 可以替換舊 soft preview。
Y7 owner-cancel 因此限定於沒有被合法新 soft preview 取代的 owner。
被拒絕的新預覽、排他候選與不合法跨家族取代，不能撤銷原候選的精確取消權。
裁判同時核對原家族、新家族及接受結果，不因新回應 `ok` 就認可跨家族取代。

App 先恢復同服務的編輯 Web Lock，再執行 `preview-recover-exclusive`，最後讀取物件。
唯讀分頁不送回收；同頁同服務成功後不重送；未知結果保持可重試。
原生命令只丟棄獨占候選，不轉交 token、不改正式 World、定義、ID 狀態或歷史，也不清 soft preview。
正常表單仍使用原 token／ownerKey 精確取消。

## 依據與授權

排他候選（R03、角材編輯、互頂、PF-6、PF-4B 快照）待確認時，新的預覽一律回 `PENDING`，第一份仍可確認。
main 上原生同樣只有一個候選槽，但角材編輯的第二次預覽會取代第一份；本片改成先到的保留、後到的被拒。

- 這是宿主層的排程，不是條文要求。I8／I8a 規定只能確認看過的那一份、確認時不得換成另一份；沒有規定第二次預覽要被拒還是取代。條文既不要求也不禁止獨占。
- 條文規定的結果沒有變：只有看過的那份能確認，World 只在確認時改變。R56「有未確認預覽不是拒絕啟用的理由」照舊成立。
- 使用者授權：2026-12-10 獨立複審查過 `決策佇列.md`、`需求帳.md`、`BACKLOG.md` 與 #498、#516、#562、#382、#128 的留言，沒有找到使用者對這個政策的指定；當時也沒有對到 `決策佇列.md`「2026-12-05 決策包 14 題 🔒」第 12 題（main 維持「取代」）。#593 終審指出這個衝突後，使用者 2026-12-19 同意保留本片的獨占政策，取代第 12 題對這五類候選的部分，見 `決策佇列.md`「2026-12-19 整疊保留獨占預覽」一則。條文仍未定，這不是條文要求。
- 真 App（1400 與 390）上，互頂與一般角材編輯兩個方向在 main 與本片的每一步結果與 API 序列相同，表單流程走不到原生 `PENDING`。跨工作區的交錯（角材編輯與 R03／PF-6／PF-4B 之間）沒有在真 App 走過。

`prepareExternalPreview({kind,owner})` 先核本機狀態，等待 R14 的
`InfiniteGridWorkspace.retireForExternalPreview()`，再核 context、frame、project/native revision 與 session。
等待期間不取得新 lease。HTTP 前第二次核對必須收到同一個 owner 物件，kind 相同不足以授權。
沒有自己 token 的 native `PENDING` 只釋放本次新 lease，不取消別人的候選。
未知傳輸與不完整成功回執仍保留原清理及查回執能力。

## 三處舊斷言

| 原測試 | 調整 | 保留的判準 |
|---|---|---|
| PF6 stale selection／unknown／duplicate | 先精確取消舊 selected candidate，再驗非法新選取 | 過期／非法選取零寫入；已取消舊 token 不可確認。獨立 H4／Y3 回歸另驗被拒嘗試不能撤銷原 owner |
| timber C04 | 無效單支候選精確取消後，才送兩支完整修改 | 全欄位先組成再驗證、整筆有效、位置身份不動、一筆 undo／redo |
| timber C10 | 缺 custom priority 的候選精確取消後才送合法修改 | 未指定的來源綁定保留、精確 priority／direction、placement order 不動 |

R03 late-reply 測試改以實際 transport 到達的 Promise 作同步點，再變更 revision。
晚到成功候選須精確取消的斷言保持；新增測試另驗派送前等待期間的取消、改值、關閉與切 mode 須零 POST。

## 宣告與驗證界線

新的 native suite 使用 `native_registry.init_suite`；canvas 使用 `canvas_registry.stageModule`；
架構片段使用 `architecture_contract.fragment_manifest_files`。宣告保持 pending／candidate，
既有 census、golden、時限與來源 pin 不以手寫數字續綠。

P4923／P4953 保留原測試；P5354 交付真 `Page.reload`、重新進場預覽與精確取消測試碼。
它們都 **未在 Chromium 實跑**。正式 census、canvas measurement／slots、完整 coverage 與
ME／AE freshness 由套用端依最後來源產生。本輪 Node、真 bridge、裁判及撤回輸出隨 issue #382 交付。

PF-6 App、PF-4B 原生、PF-4B App、PF-5 各自接續本片。
PF-4B 的原生命令及 App 入口須在對應片加入後驗證，不能以 kind 協定測試冒充已驗 UI。
全列採入並通過終審後才關閉 #498、#516、#469、#474、#515、#486；本片不關閉任何 PR。
