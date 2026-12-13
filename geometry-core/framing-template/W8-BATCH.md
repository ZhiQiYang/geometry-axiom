# H2 多面整批接入註記

下文保留 #510 原契約與歷史量測，不能當成本列車的通過證據。H2 實際結果以 issue #205 每片完整 SHA、原始執行輸出及差異雜湊為準；未列出的原生／Node／Chromium／正式全域 gate 均未驗。

H2 維持完整 flat-ceiling/1、flat-ceiling/2 白名單；其他五種形狀仍明確拒絕整批。正常 App 共用面內工作、原有預覽持有者及一次確認歷史；逐面明選來源，任何一片失敗就不提交。原生 framing-template-batch-read 直接揭露八種資源的 used/limit 與 maxFaces；Python 只做 JSON 及傳輸檢查，不另保存固定 16 的容量權威。實際限制與第一超額面由同一 native preflight 回報。

原 fixed56-4 preview 180 ms 門檻保留；歷史 185.637619 ms 超額沒有刪除、改判或以不同機器的快樣本取代。新的完整樣本比較也不使用 probe 自動提出的新上限。

---

# W8：R03 多面整批，原生第一片

任務：issue #507「工作包 W8」，交付位置 issue #205。固定基底為 main
`f9c911cb17028e1fac633f15a0823f839de00ede`。本文件是設計與待套用補丁的契約，
不是新公理，也不是 App 已可用的驗收聲明。未修改 `公理層.md` 或 `需求帳.md`。

## 1. 定義推論

以下依固定基底的 `公理層.md`；沒有需要改動鎖定決策或新增條文的項目。

| 問題 | 推論與條文依據 | 本片行為 |
|---|---|---|
| 一次確認的交易單位 | I8 禁止以逐項提交、歷史群組或事後 undo 代替原子性；I8a 要求驗證同一完整候選；R56 明定一批預覽確認是一次提交 | N 面共用一個 `AppWorldCandidate`，確認一次才 publish，恰一筆歷史 |
| 某面失敗 | I⟨FT1⟩、I8、I8a 要求失敗、取消、過期均不改正式 World | 整批拒絕，不提交已成功計畫的面；使用者移除或修正拒絕列後重新預覽 |
| 復原與身分 | I8a 整筆復原；D60、D61、R56 的預覽零取號及提交一次結算 | 一次 undo 撤回全部面，redo 還原全部面；取消、失敗不消耗身分序號；undo/redo 不新配號 |
| 共牆相鄰房間 | D11 的固定關係與 I11 的重疊域屬各承載面；D⟨FT1⟩、R⟨FT1⟩不建立配方輸出 owner | 兩房各自產生壁邊材、來源及普通宿主；不因牆線重合自動合併或建立關聯 |
| 方向與配方 | I⟨FT1⟩要求明選來源、固定版本與框架，沒有可從另一面推得的隱含方向 | 每列必填 `corner` 與 `lengthAlong`，保留自己的版本、面材與門檻來源；將來的套用到全部只是明示修改各列輸入 |

「全部拒絕」不等於不回報其他列：已可計畫的列仍給支數，標成 `PLANNED`，
不能誤認為已接受或已提交。全部輸入合法且整體原生驗證通過才發 token 與 owner。

## 2. 第一片範圍與組合邊界

首片僅接受既有 `flat-ceiling/1`、`flat-ceiling/2` 固定政策。兩版本可同批混用，
每面可選自己的起鋪角、長軸、panel 固定版本與門檻 ParameterRef。
每面沿用單面範圍：無孔的軸向矩形、水平 +Z 框架、四條正長 FIXED RC 邊，
現存普通框架且尚未有該邊界的完成面；World 有柱或樑時拒絕，沿用主線目前的較窄範圍。
同批同一 `boundaryId` 重複即拒絕，即使 `on` 不同也不重複生成。

| 在途 PR | 讀取的完整 head | 本片態度 |
|---|---|---|
| #477 凹室／L 形 | `22e4f85d0e076034ee083fb183c6a9f1a708de7a` | `flat-ceiling/3` 明確拒絕 |
| #478 R-butt | `233097379ecdb4873fa67939686c3bdcfbf7fe30` | `flat-ceiling-rbutt/1` 明確拒絕 |
| #503 普通孔 | `124975f73fbb91636b51572f35b4a0d560a22265` | `flat-ceiling/4` 與孔洞明確拒絕，含零孔 /4 亦不自動開放 |

本片不疊在這三個 PR 上。批次自己的能力白名單與單面 parser 分開，將來單面加版本，
不能順帶開放批次。三者與本片交集在 `geometry-web/framing_template_bridge.inc`；
單面 transport 與 serve 的接線亦需合流核對。若其中任一 PR 改 head，需重做共用 helper
的三方合流、單面原測試與批次拒絕測試。要開放新組合，另以逐面 oracle 等同、完整拒絕、
容量與效能證據逐項准入；不改舊配方版本的意思。

候選仲裁與 #499/Y3 會在 `transactions.inc`、`engineering_bridge.inc`、
`timber_edit_bridge.inc` 相交。本片只保護新的 W8 候選：其他預覽不得銷毀它；
通用 engineering confirm/cancel、line cancel-preview 不得代替 batch owner。
不宣稱已修好主線所有舊功能彼此的仲裁。合流 Y3 時應保留其較完整的共用仲裁與本片測試。

## 3. 命令與封包

原生命令：

```text
framing-template-batch-preview <宿主私有 UTF-8 JSON 檔>
framing-template-batch-confirm <token> <ownerKey>
framing-template-batch-cancel <token> <ownerKey>
```

HTTP 入口為 `/framing-template/batch-preview`、`/framing-template/batch-confirm`、
`/framing-template/batch-cancel`。前者只收 JSON bytes，路徑由服務建私有暫存檔並在 finally
刪除；通用 `/api` 不接受客戶端傳入 batch-preview 檔案路徑。確認與取消只收
`{"token": <uint32>, "ownerKey": "<64 hex>"}`，不接受可拼接命令的字串。
可帶既有 request-id/session 回執標頭；同一 request-id 與相同 bytes 的重送沿宿主回執去重。

預覽 envelope：

```json
{
  "schema": "framing-template-batch-generate/1",
  "expectedRevision": "原生回傳的 uint64 十進位字串",
  "contextKey": "原生工作區的 64 位十六進位字串",
  "definitionFingerprint": "原生讀取回傳的完整 World 指紋",
  "faces": [
    {
      "boundaryId": 1,
      "on": 1,
      "template": {"id": "flat-ceiling", "version": 1, "policyFingerprint": "讀取結果的固定政策指紋"},
      "parameters": {"panelWidth": 915, "panelLength": 1830, "gap": 2, "timberWidth": 27, "timberDepth": 33, "maxSecondarySpacing": 367},
      "layout": {"corner": "min-min", "lengthAlong": "v"},
      "material": {"boundary": "rc", "timber": "literal"},
      "sources": {"panel": {"id": "明選的來源", "version": 1}, "threshold": {"parameterId": 90, "fieldId": 1}}
    }
  ]
}
```

上例顯示欄位形狀，字串佔位不是可送入的真來源；尺寸例值是測試所明建來源，
不是讀不到來源時的預設。批次一至十六列，依輸入順序列摘要與判定累計容量。
來源值仍由既有單面原生 parser 核對，不在 Python 或瀏覽器重算幾何。

成功回傳 `schema: framing-template-batch-preview/1`、共同 token 與 owner、
`existingMembers`／`addedMembers`／`totalMembers`／`capacity: 512`，以及每列的
`index`、`boundaryId`、`on`、`memberCount`、`cumulativeMembers`、`code`、`error`。
每列 `preview` 是既有單面格式的完整原生結果，包含逐支 D7 幾何、支撐及來源。
v2 的 definition fingerprint 指整份批次候選；不冒充單面自己的 World hash。

失敗時 `ok:false`、`valid:false`、`token:null`，不發 owner。
可定位的錯誤給零起算 `failedFace`。容量列另外給 `resource`、`required`、`limit`；
依輸入順序指出第一個使既有量加新增量越界的面。
所有面可計畫時 `countsComplete:true`，總數是完整提案的總數；任何面無法計畫時為 false，
支數只是可計畫部分，不可當成完整總量。全域驗證失敗無法歸責某面時，
`failedFace:null`，保留批次錯誤，不捏造是哪一面。

容量除了全 World 的 512 支，亦預檢 guides（整疊上為 H1 的 GEO_GUIDE_CAPACITY 128）、placements 16、grids 16、
finish/fill/derived host 各自上限與 named values 64；序號與正式放置順序耗盡仍由原生確認守門。
因此常見房間可能先撞 guides 或 placements，不承諾十六個任意房間都可同時排。

## 4. 原生組合與效能驗證方式

W 的單面幾何建構器不變。將既有 H 組合拆為共用步驟：host、grid、marks、members、
實際 D7 footprint 與 R43 支撐核對。單面保留原順序；批次在同一 private World 分三段：

1. 建全部普通 finish/fill/host，完整驗證一次。
2. 建全部 grid/spec/guide，完整驗證一次。
3. 建全部普通 timber/D7 placement，完整驗證一次，再逐面核實實值與支撐。

只有 private candidate 的普通 spec/guide 逐行重驗暫緩，旗標在所有成功與失敗出口恢復。
確認仍重驗同一封存候選一次。沒有以歷史群組代替原子性，也沒有保存結果快取。

量測沿 X7 的方法：官方來源指紋 fresh 的 O2 bridge、每組五個新行程、write/flush 到完整
JSON 行的 wire time，JSON parse 另外記錄；第一筆與最慢值全保留。另一支觀察 binary
只統計真正完整驗證入口，不把其耗時混入正式數字。使用 16 MiB stack。

矩陣包含 N=1/2/4/8，每面固定七支；另固定總五十六支改面數，以分開觀察分面成本；
八面各六十四支是精確 512 的容量邊界診斷。後者是低副骨數的長條合成案例，
不是 X7 的代表住宅。每組另跑同初始 World 的既有單面逐次 preview/confirm，
核對各面幾何與最終普通定義 dump bytes。

預算依 X7 的 `max(25, ceil((max_ms * 3 + 5) / 5) * 5)` 毫秒規則產生提案，
需套用端在其 runner 重測後登錄。未借用 PR #496 未合併加速版的數字當成本片基線。
本片不新增 N 次「對逐漸變大的候選」完整求值；這不等於宣稱既有核心 V(M) 對總角材數 M
具有線性複雜度。量測結果、慢值、對照與校準預算見交付原始報告。

## 5. oracle、撤回與回歸

新 native suite 使用獨立 Python oracle 建構及獨立 checker；四起鋪角、兩版本、不同框架，
窮舉兩面全部非空子集與排列。逐面對同一未變更 World 的單面完整 preview：只正規化
交易 token/revision/整體 hash 與生成 host id，不刪幾何、來源、支撐或料件欄位。

其餘驗證包括後面某面拒絕時全部零寫入、真實已放置既有料 446+66=512 接受及
447+66=513 拒絕、guide/placement 上限、同 boundary 不同 on、共牆兩面不同 panel 厚度、
一次 undo/redo、冷開不再執行 generator、身分帳零取號、錯 owner／錯命令與候選覆蓋。

`tests/diagnostics/w8_batch_withdrawals.py` 以隔離的實際 C include closure 撤回關鍵守門，
要求原版 0／撤回版具名 assertion 1／精確還原版 0；編譯、import、種子或 timeout 失敗不算殺到。
`tests/diagnostics/w8_batch_browser.cjs` 在真 Chromium 1400/390 建正常新專案工作階段後，
從同源 HTTP 實測原生批次契約。這是第一片的瀏覽器傳輸驗證，不是多選 App 入口驗收。

新增 suite 片段由 `native_registry.py --init-suite` 產生，保持 pending-ci-census。
不手填正式 count/cost、不改既有 timeout/golden/pin；正式六片須由套用端真 CI 量測、導入。
架構 source 只新增兩個片段；衍生 scan、mutation receipts 等由正式工具重產。

## 6. 第二片 App 計畫

待第一片套用結果回來後，沿既有下角材操作增加明選面清單。每面一列顯示房間、配方、
起鋪角、長軸、來源、支數與狀態；可展開原生逐支預覽，選列時定位該面。
提供明示的「將此方向套用到已選面」，保留逐面覆寫；不同 frame 的方向以各面 u/v 表示，
並顯示原生框架方向，避免把沿 u 誤認成全世界同一方向。

表尾列既有支數、這批新增、確認後總量與所有相關容量。任一列拒絕，確認按鈕停用，
定位該列並保留其他草稿；移除失敗列或改參數後重新向原生預覽。任何輸入改動先取消舊 token，
確認一批、取消整批，與既有候選租約共用仲裁，不新增永久 toolbar 按鈕。

第二片 T 必須真 Chromium 1400/390 走使用者選面→逐面改方向→整批預覽→取消／確認，
核每列值來自原生；一次 undo/redo、另存全新工作階段冷開，以及任何面拒絕／來源過期。
窄畫面逐列展開並保留總計與取消入口，不以不可操作的大表格承接。
確認後一般畫布的骨架可見／可選依 W1/A2 承接，不以本片的 API 測試代替其驗收。

需求帳 R03 建議只增記：多面整批 W8 原生首片已交設計與待套用 T/P；App 入口第二片待做；
可用矩形 /1、/2，其他配方組合拒絕。出現實作 PR 後才記 L2，合併後才 L3，
第二片真 App 路徑實核後才 L4。本次沒有需要使用者拍板的新增條文或鎖定決策變更。
