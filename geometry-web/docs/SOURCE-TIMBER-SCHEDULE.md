# U1：來源面、派生宿主與現行裁切需求

本片基底：`c788e9cb10592bb9ce7daf6c9f7e2c6a7bd8e728`。
任務為 issue #519 U1，設計／T／P 交付在 issue #47。
本文件記錄讀取與呈現契約，不修改 `公理層.md`，不宣稱已合入 main 或已達新 L4。

## 範圍與定義依據

需求帳 D16 是料單功能，不是公理 D16 的邊界材條文。
D4／D45 規定確認後構件是實際派生宿主上的一般 D7 角材。
D49 允許同一 World 的多個承載面範圍聯集，按 typed timber id 計件。
因此來源面入口可以提供明示的聚合檢視，但不能改寫每列真正的宿主，
也不能由入口面推定物件所有權。

正式關係由原生讀取：

`PlacementSurface.derived_fill_id → PanelFill.finish_id → FinishSurface.boundary_id`

完成面引用的是 D3 邊界，不是特定普通 D4 placement。若同一邊界有多個普通
placement，各自的來源檢視都包含該普通宿主本身及同一 D3 的派生宿主，
不含其他普通 placement 的直屬角材。名稱、座標、配方、框架相等不是關係證明。
配方不是生成物 owner（D⟨FT1⟩）。

本片不增加專案總料單，不混合 live World 與保存模型；PR #472 的保存模型
逐列來源診斷與 research S2 不是前置依賴。不啟用未採納的 R05 條文、
`timber-takeoff-sets/1` 或 `cutting-plan/2`。

## 原生讀取

`references` 同一 World 快照新增 `scheduleScopes`：

```json
{
  "schema": "native-timber-scopes/1",
  "ok": true,
  "scopes": [
    {"surface": 1, "boundaryId": 1, "hosts": [
      {"surface": 1}, {"surface": 2, "fillId": 1, "finishId": 1}
    ]},
    {"surface": 2, "boundaryId": null, "hosts": [{"surface": 2}]}
  ]
}
```

`surface` 永遠是承載面 id。`boundaryId:null` 表示派生宿主或無 D3 引用的
普通自帶矩形宿主。宿主／角材的 typed id 0 仍是有效身分，不可當成缺值；
是否具有 D3 引用另由原生的 `boundaryId` 明示。
每個範圍第一項是自己，其餘派生宿主按 id 排序。各 scope 按 surface id 排序。
原有 `timbers`、geometry、材料末端及來源指紋語意不變。

任何派生鏈缺失時，回 `ok:false, code:"SOURCE_CHAIN_INVALID", scopes:[]`。
這是 `scheduleScopes` 自身的失敗，原有 references 欄位仍可讀。
前端不能把缺失、未支援、重複 scope／host 或不完整來源當成零件數為零。

`TimberSchedule.derive()` 保留單一實際宿主語意；保存模型料單及
`cutting-plan/1` 的既有呼叫不受聚合預設影響。
`deriveSource()` 消費原生宣告，對各實際宿主沿用既有列導出。
每列 `surface`／`id`／`L`／`A`／`B`／來源指紋保留原值。

## App 路徑與定位

下角材確認 → 關閉骨架表單 → 來源面「構件 → 角材」。
既有範圍選單在有派生宿主時提供「本承載面與此邊界的派生宿主」，
並保留「此承載面的全部角材」與明選集合。摘要列出來源邊界與實際宿主。
料單不再被 `fe.timbers.length`（只代表本宿主的可編輯集合）擋住。

直屬角材沿用面內定位／編輯。派生列只提供唯讀定位，沒有從來源面刪除的
控制：點列 → 既有專案三視圖 → 同一 typed timber root 高亮 → 既有唯讀物件屬性。
先核同一來源指紋，再以 `WorkspaceView` 原生 ops 的 owner 確認實際圖形。
取景只操作已畫元素的顯示外框；不由 SVG 計算料長或宿主變換。
定位維持 context／revision／history frame／native revision／session 的有效期；
過期讀取不能導覽或安裝屬性。來源失效、原生 view 沒有該 root 時明確拒絕。
切換三視圖前同步捕捉本次 navigation，等待期間的新導覽不能被舊定位認領。
900 px 以下先備妥同一物件的唯讀屬性，再收起覆蓋畫布的抽屜，讓定位目標
留在可見畫布；使用者仍從既有「檢查器」入口讀取。保留既有 SVG Tab 順序。

這條定位不代表來源面已有全部骨架疊圖，也沒有開放派生宿主面內工作區。
後兩項仍屬 U3；保存 3D 空間納入骨架仍屬 U2。

## 裁切與採購

沿既有「料單檢視 → 裁切與採購…」。`cuttingScopes()` 將同一份已核對料單
按實際宿主分組為非空明選 `{surface,ids}`，保留原生身分並排序。
來源面本身零支時不會額外提交一個空的全部範圍；I59 的 `SCOPE_EMPTY`
仍維持原意，不為 U1 放寬。完全空料單不能建立需求。

使用者明填現有裁切設定；不補鋸縫、餘量、留用下限或材料鍵預設。
求方案、採購支數、守恆、匯出均沿現行 `/1`。對話框允許一次接收多個
明選範圍，保留原有單一 `scope` 呼叫方式與同世界 typed id 去重。
方案列的定位帶該方案的 World 指紋及實際宿主，不能誤用最後一次加入範圍的
來源面資料。保存設定是既有專案交易；求值／定位／匯出本身不改 World 或歷史。
定位 callback 固定開窗時的專案 context、contextToken 與服務 session；正常
保存設定產生的 revision／undo 紀錄不會誤使它失效。已替換或關閉的對話框、
已失效的方案及換過 contextToken 的舊列不能再定位。

## 驗證與交付

- `tests/test_source_timber_schedule.py`：真 R03 policy A 確認 15 支、原生及
  bridge 同份關係、同邊界多 placement、不同邊界隔離、Undo／Redo、場景重開、
  無效鏈與 project view owner；並以同次真 references 走 Node 裁切及獨立 CSV 核對。
- `tests/test_source_timber_schedule.js`：來源聯集、保留精確宿主 API、無效／
  重複來源拒絕、typed id 0、原生尺寸、明選裁切、空範圍與過期匯出。
- `tests/test_source_schedule_app.js`：實際 App renderer／事件在有限 VM DOM
  執行，驗空直屬集合仍可見料單、裁切接線、定位與遲到讀取失效。
- `canvas_sections/P5191.js`：真 Chromium 1400×900、390×844，UI 生成並確認、
  料單、Undo／Redo、裁切設定、採購與 CSV、首末構件定位、真 `.gcanvas`
  磁碟下載及原檔重開。這是同服務／同瀏覽器程序重開，不冒稱新程序冷開。

**P5191 未在 Chromium 實跑。** 本環境的 `/usr/bin/chromium` 啟動器找不到
`/usr/lib/chromium/chromium`，在第一個斷言之前結束；這不是產品紅，也不是
雙寬度綠燈。模組已寫好原生 owner／尺寸、未遮擋命中、真下載與重開的斷言，
由套用端在 runner 實跑；本機 Node VM 不提供瀏覽器排版、焦點或下載證明。

新套件／段落由工具建立獨立候選片段；原始 T 紅、P 綠、具名撤回與實際
瀏覽器結果見 issue #47 交付。候選片段的 `pending-ci-census`、零 count／
null cost 不等於正式驗收。套用端仍須用正式 workflow 量測並採入真原件，
重產必要 ME／AE，跑現行完整守門；不改歷史 seed 或手寫成本。

未修改骨架生成器及 E2E-1 的既有鋪排限制。E2E-2 前半與 E2E-3 只在此片
實測範圍通過時才能記為已解；不能據此宣稱 PDF→採購全流程完成或升需求帳層級。
