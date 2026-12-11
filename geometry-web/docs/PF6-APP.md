# H4-02 PF-6 App：一般面表單與共享候選接線

工作包 C（issue #454）、R2（issue #461）及 H4（issue #535／#536），補丁交付在 issue #128。
本輪 main：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`；前綴是依仲裁重建的 H4-01（原文寫「使用者指定」，2026-12-10 複審查不到出處，已刪）
`b0b4718ceaa2e2cbf65f6200428a65bf1f8b02c8`。#469 全部 commits／留言與裁定 7248012394
是待修來源；7326081726 的補充測試另接本前綴重跑，不借用其不同基底的通過結果。
原生 PF-6 已由 #447 進 main；本片是尚待套用、正式 CI 與真 Chrome 核對的 App 候選，
不把補丁交付、Node／原生測試或設計文件當成 L4。
不改 `公理層.md`、生成演算法、R43 門檻、既有歷史 golden 或存檔格式。

## 使用者路徑與範圍

既有物件面 → 面內屬性檢查器 →「面設定…」→「完成面／骨架…」→
「完成面與鋪排」表單 → 已確認鋪排的「建議角材」。
若面或鋪排仍有草稿，先走原流程確認；PF-6 不暗中把其他草稿併成交易。
子表單取代同一區域的內容及操作列，離開後回到原鋪排；不新增工具列或常駐入口。

1. 明選 A、B 來源和主／副方向。來源可以是直接值、既有規格、固定版本材料 A／B 欄、
   或工程參數卡的指定欄位。初態空白；不猜規格、不把同數值來源合併。
2.「取得建議」只分析。建議初態全不選，可以逐項勾選或全選／清空。
3. 明按預覽才以完整選集呼叫 `pf6-select`。任何選集或輸入變動立即撤銷本機可確認 token，
   完成舊候選精確取消後才建立新候選；不拿舊建議的長度冒充 selected 世界的結果。
4. 表單顯示同一 selected 候選的 A／B 來源及生效值、主格／宿主來源、各支前後尺寸、
   中線與世界幾何、去重後支數，以及完整既有 `panel-fill-workspace/1` 投影的逐片／縫／
   邊／R43 寬度和門檻。無效或不完整時仍可看診斷，但不能確認。
5. 取消只釋放候選與租約，不變 world、配號、保存狀態、附件或歷史。
   確認只使用原 token／session／context／revision，一次共享歷史；一次復原／重做回完整前後世界。
6. 正式結果是既有普通 D7、衍生宿主與 from-fill 主格，沿既有 `.gcanvas` 定義保存與開啟。
   不保存建議 token／setKey／generation，不增加 PF-6 recipe 或新 archive format。

第一片只對正式 fill 做 PF-6 建立：HTTP 明確要求 `pre:[]`、`post:[]`。
原生 builder 的任意外層 DSL、跨 fill 編輯／刪除或其他批次操作不在此 App 入口。
同一面重開功能會從當下正式世界重算，不自動復活先前候選。

## 與 R03、其他候選與派生宿主的關係

R03 與 PF-6 共用單一角材候選 owner，不能同時持有預覽；先完成或取消一方，再取得另一方。
本片保留 #533 的樑／板分層與既有完成面明選 reuse。已有完成面時，R03 依既有
明選來源核對 fill、宿主與主格；不暗猜、不複製新來源，也不恢復舊版一律拒絕的規則。
候選存在時，另一條寫入入口仍須先完成或精確取消原候選；取消後才可依目前正式來源重新分析。

反向可分析：R03 先確認後，PF-6 使用 R03 已建的那份 fill、派生宿主和 from-fill 主格。
B 必須與宿主 h 相等，主格須同 fill，主支軸須一致。R45(3) 省略已有承接的外邊；
同位板縫候選沒有自動沿用既有角材的規則，仍由原生逐條求值拒絕不成立候選。
App 不另造跨流程去重、不重寫 R03 recipe；對 R03 的既有鎖定政策與生成規則零變更。

確認後派生宿主的物件畫布、面內畫布、宿主卡與參數使用處顯示由工作包 A 負責。
本片的實機核對範圍只有這個表單與既有三視圖；三視圖仍待真 Chrome 留原件，
不能把表單 SVG 或 Node renderer 當成三視圖驗收。

## 同一候選的原生投影

`panel_fill_builder_bridge.inc::pf6_json_app_view` 在既有 suggest／select JSON 增添 `appView`，
直接重用 `json_panel_fill_ui_contract`，不新增提交或驗證路徑。
schema 是 `panel-fill-builder-workspace/1`，revision、setKey、generation 保留精確文字。
`input` 保存完整 typed source；`host`／`grid` 表示同一交易的存在或建立；
`timbers` 列出候選前後世界中所有角材的來源、尺寸、中線與世界幾何；
`uiContract` 直接重用既有 PF 投影，完整性是所有子投影的合取。
`ok:true, valid:false, error` 代表整輪分析失敗，即使 entries 還有前段資料也全部不可勾。
預覽只帶 `createdDefinitions` 的 kind/tempKey/candidateId，並要求
`candidateIdsAreTemporary:true` 與 `idMap:null`；畫面標示暫號，正式 idMap 只讀確認回執。
逐項 clause 與原生診斷原樣呈現，不從 JS 解析訊息另推幾何規則。

原生 oracle `tests/pf6_app_oracle.py` 先自行建構預期角材，再用獨立區間聯集檢查 R43。
300×300、板 100×100、縫 3、X=8 的具名 fixture：A=27／B=30 時全選 16 個來源去重為
12 支；移除第一條主支的三個 alias，13 個明選來源重算為 9 支，副支最終長度為
`164,164,55,164,164,55`。六組 A 與結構側掃描、typed 來源、既有同值不同 h 來源、
mainAlong 保留都由原生測試逐值比較。這些是 oracle 幾何值，不是 canvas assertion count。

## HTTP、回執與本機 owner

`/panel-fill/builder/suggest` 與 `/select` 使用既有 1 MiB 限制，要求目前版本、session、
UUID requestId；回執綁原始 body SHA-256，重播不重做。server 自建短命 JSON 檔，
客戶端不能以 `/api` 提供檔案路徑。ACK 仍限 256 筆、互不重複、不得 ACK 本次 request。
terminal `pf6-confirm`／`pf6-cancel` 必須帶回執，token 是 1…4294967295 的精確正整數。
suggest 與空選 NO_OP 持共用租約但 token 為 null；非空 SELECTED 候選（含無效）才有正 token。
無效候選也要精確取消。宿主、工程參數卡及欄 ID `0` 仍合法，不能混同候選 token。
服務只把自己的暫存檔交給 bridge；`ask_bridge` 的 Windows→WSL 路徑轉換明列
`pf6-suggest` 與 `pf6-select`，兩者各有功能測試及具名撤回。

回覆中斷只查原 requestId／原 session，不重送。direct terminal 回覆也須帶原 session；
缺少或不同時不能直接寫本機歷史，只查原回執。退休表單仍以原 owner 核對 late receipt，
不拿新表單或新服務的回覆替代。尚未送出的連線 gate 明記 `sent:false`，不能進等待不存在
回執的 unknown；保留原候選供連線恢復後明示確認或精確取消，freshness 已變時只能清理。

`ReferenceWorkspace` 的 PF-6 綁定保留 uint64 十進位文字，不能先轉 Number 再比較。
共享 observer 同時處理既有數字回覆和 PF-6 文字回覆，host 各命令分類分別有斷言及撤回。
只有已觀察、native definition revision 不變的純 `canvas-pos` 可以更新 presentation pin；
真正世界變更、session／context 變更仍使候選過期。確認移交租約後的舊 owner 清理是安全空操作，
不清掉新 owner。pending 候選也納入既有開檔／切換／保存限制。

## H4 精確移交與跨功能交錯

Session 在取得自己的 PF6 lease 前，先等 H4-01 中央 `prepareExternalPreview` 清理既有
R14 候選；select 同樣經中央入口。等待前保留輸入、選集、revision 與 owner，等待後再核對
原 session、專案／面 context、native revision、輸入、選集、取消與退役狀態。等待期間取消
立即作廢該次準備，零送出、零取消他人候選；晚到 select 只精確清理自己收到的正 token。

真 Workspace → Session → App POST 每一層傳遞同一個 owner 物件。kind 字串或複製物件
不能借用 lease；App POST 在 await 前後均重驗 owner 與完整 body，通過後才配 requestId。
原生確定回 PENDING 而本次沒有 token 時，釋放自己剛取得的 tokenless lease，不送 foreign
cancel，也不讓本機永久卡住。明確 `sent:false` 保留為可重試拒絕，不等待不存在的回執。

select 成功但缺少正 token、也不是具完整零變更證據的 NO_OP，屬結果未明：保留原 owner、
requestId 與 session，只查原回執。一次 recovery 仍處理其他完整回執，不 ACK 不完整者。
退休表單維持原 lease，直到原回執可核對並精確清理；不借新表單 token，也不重播提交。

H4 Node 套件跑實際 Session、Workspace、App POST／recovery 與固定來源 R14 provider。
真 bridge 套件再以原生 R14、R03、PF6、料單讀取／保存交錯核對零寫入、foreign candidate
保留、一次共享歷史與整包 undo／redo。Node DOM／fetch 接點是具名替身，不能當 Chromium。
P1286 已含兩個視窗寬度的正常使用流程、未取消候選 Page.reload 與第二頁唯讀零回收測試；
作者環境尚未實跑 Chromium，所有 browser 通過值、cost 與正式採證均保持待驗。

## 片段、來源 pin 與正式採證

兩處既有能力清單守門是具名遷移：原五項 `read, edit-definitions, read-layout,
read-support, create-from-fill-grid` 的內容與順序不變，恰好增加第六項 `suggest-timbers`。
仍以完整有序陣列判斷，未知、缺漏、重複、錯序均拒絕；舊五項不得啟用 PF-6。
UI14 原本禁止 PF-6 入口，現在改為恰一個正式 `data-pf-action="suggest-timbers"` 入口，
草稿／父候選時禁用，PF-4B／PF-5 仍未開放；保留原單一檢查及 assertion count。
這是本片明示的新能力契約，不以換 selector、略過測試或寬鬆集合判斷續綠。
UI14 的 exclusion SHA 由原 encoder 產生並列明前後值；UI13 原六項撤回名稱與殺點保留，
只把 requestId 錨點對齊現在先固定的 originSession。

新增七份 suite 片段：原 PF6 host、Session、UI、appView、HTTP，加上 H4 handoff 及
H4 真 bridge 交錯；另有 P1286 strict module 與本片架構 source／exclusion。
`tests/diagnostics/stage_h4_pf6.py` 呼叫未改的架構 encoder，只輸出逐檔審過的作者宣告；
新 suite 由原 `init_suite` 產生 pending census，P1286 由原 `stage-module` 產生 candidate。
成本、正式 count、ME、AE 都由原工具／workflow 實跑，不由本片填值。T 與 P 路徑不重疊；
所有測試、替身、舊能力期待值遷移與測試來源 exclusion 都在 T，產品與產品來源宣告在 P。

`serve.py` 的新增路由已逐段重審：只新增 bounded PF-6 POST admission、server path 轉換與
受控 terminal；`do_GET`、scenario query 選取、index 路由及 iframe driver 未變。
`htmlEmbedRoutes` 只把這支已重審 router 的精確 LF SHA pin 更新；driver pin、load/reset
次數、receiver、target、query 等限制全保持原值。stage helper 限定 reviewed after SHA，
任一新 router bytes 必須重新審查，不提供 refresh-all。

由套用端先跑七個新 suite 的正式 census／cost 導入，再跑 Canvas section measurement
量測 P1286；因 `serve.py` 在 P2052 driver identity 內，P2052 也須正式重新量測／導入。
之後完整 native 十二片、canvas 兩片、complete coverage、其他 browser gate、ME、AE 及
API 對抗審查全部仍照原守門。候選 0/null／pending 記錄在正式導入前被拒絕是預期，不能續綠。

新的服務層自動裁判由 HTTP suggest → select → confirm → dump，停止舊服務後，
另起新程序及 session 載入原 scene，逐字比對 dump、typed source、派生鍵與 R43。
這不是一般 `.gcanvas` 開檔的 Chrome 驗收。可執行命令、待跑 Chrome 撤回、
另存／新服務新 profile 冷開及唯讀 probe，見
[`tests/diagnostics/pf6_app_browser_plan.md`](../../tests/diagnostics/pf6_app_browser_plan.md)。
診斷撤回收據不冒充正式 mutation ledger。作者環境已跑項目由 issue #128 的原始輸出記錄，
本文件不把未執行的 Chrome、Windows 對話框、實體觸控／IME、輔具或 L5 寫成通過。

## 後續順序與檔案交集

本輪順序是 H4-01 仲裁 → H4-02 PF6 App → PF-4B native → PF-4B App → PF-5。
後片在本片完整 parent 上累積，不把不同前綴的共用檔整份覆回。PF-4B 沿既有交易明示
來源跟隨／獨立快照、失來源與刪除，再核對保存往返及一次歷史；PF-5 接續既定空間面與
樑分層工作。本文件不把前片本地通過推成後片完成。

交集為 `app.js`、`reference-workspace.js`、`index.html`、`project-store.js`、`serve.py`。
保留 #533 beam／reuse／material-list 與 H4-01 precise owner、reload recovery 接線。
後片若再改 `serve.py`，須重審精確 router 來源並正式重測 P2052；本片保留 P2052 舊
cost／driver pin 原位元組，來源失配列待重產，不能用更新作者來源宣告替代正式量測。
