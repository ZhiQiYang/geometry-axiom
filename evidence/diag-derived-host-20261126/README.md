# 根因診斷：R03 確認骨架後，角材在物件畫布與面內看不到（2026-11-26）

任務：issue #455 留言 7169923545（T6）。T6 初版範圍是診斷，**不修產品、不改產品測試**；後續診斷工具的隔離測試與修正另列於本文件。
基底：main `b3c4b981bb96b118c1c05b7a1bd98062d710c8b2`（乾淨工作樹 `git worktree add --detach`，跑完 `git status --short` 0 行）。

**T19 證據界線**（#455 留言 7175170874）：腳本修正後未重跑，既有收據由修正前的腳本產生。本次只測啟停邏輯、以既有檔案核對數據，沒有重走 T6 的 bridge／瀏覽器診斷。下文的 PID、截圖、`PASS` 和結束碼都是 T6 紀錄，不是 T19 的執行結果。

**T31 證據界線**（#455 留言 7192147482）：原 PR 說明的「27 檔、沒有改測試」描述 T6 初版；到第二輪受審的 `03a84844` 是 29 檔，多出 T19 的 `owned_server.py` 與 `test_serve_wt.py`。T31 改診斷腳本並新增走查身分隔離測試，沒有改產品或產品測試。兩支走查已對本次啟動的服務重跑，結果見下方「如何安全啟停與走查」；未重跑整套三場景診斷。庫內 T6 收據、日誌與截圖都未覆寫。

## 結論（先看這裡）

#449 列的六個症狀**不是同一個根因**。共有三個根因，另有兩項跟派生宿主無關，是一般畫面本來就沒有的呈現功能：

| 症狀 | 錯誤值 | 根因 | 取不到的確切位置 |
|---|---|---|---|
| S1 宿主卡尺寸 | `1×1 mm`（副標「自帶矩形 · 無邊界」） | **A** | `geometry-web/web_bridge.c:847-860`：`cmd_objects` 對 `boundary_id==0` 的 placement 一律輸出 `p->rect`；派生宿主的 `rect` 是全 0（`geometry-core/derived_placements.inc:15` 寫入時 `PlacementSurface p={0}`，幾何只放在 `components[]`）→ `objects.faces` 的 bbox `[0,0,0,0]` → `geometry-web/app.js:2352` `Math.max(1, …)` → `app.js:2379` 顯示 1×1；副標寫死在 `app.js:2322` |
| S2 檢查器外框尺寸 | `0 × 0 mm` | **A**（與 S1 同一筆資料） | 同上的 bbox；`app.js:10025` 直接相減，沒有 `Math.max`，所以是 0 |
| S3 面 1 面內看不到角材（及主格） | 「尚無角材」、0 個命中點 | **B** | `app.js:3318` `feSurf(1)` 只找 `surfaces[].boundary===1` 的 placement → 1；`app.js:4733`／`4737` 用這個 sid 過濾 `references` 的角材與網格。53 支角材與 from-fill 主格都在 placement **2**；`surfaces` 回 placement 2 的 `boundary:0`（`web_bridge.c:669`），沒有任何欄位把它連回面 1 |
| S6 宿主卡無法進入面內 | 「進入面內工作區」停用 | **B** | `app.js:10089`（kind 為 placement 一律停用，title「placement 面沒有邊界可編輯」）；清單雙擊 `app.js:9887`、`openCanvasObject` `app.js:10243` 同樣拒絕 |
| S5 X 參數卡 | `0 處使用` | **C** | `parameters.js:53-58` `usage()` 只看參數卡互引、網格系統 parameterRefs 與 `oc.parameterUses`（`app.js:2537` ← `objects.parameterUses` ← `web_bridge.c:930` `json_parameter_uses`）。`geometry-web/parameter_bridge.inc:6-48` 沒有列舉 panel-fill 的 gap／stagger／threshold。核心的 `parameter_uses`（`geometry-core/parameters.inc:550-557`）**有**列 panel-fill，所以是橋接層另寫的第二份清單漏列 |
| S4 物件畫布看不到角材 | 0 個角材元素 | **D（非派生宿主問題）** | 物件畫布三個繪製函式 `faceCard`（`app.js:2308-2380`）、`renderObjects`（`app.js:2515-2571`）、`drawObjects`（`app.js:2574-2685`）完全不引用 timber。**一般承載面上的角材在物件畫布也看不到**（對照組實跑：`demo-two-timbers.scene` 面 1 有 5 支角材，物件畫布 0 個角材元素） |
| S7 三視圖選取只寫「角材 N」 | `角材 3` | **D（非派生宿主問題）** | `app.js:1105` 選取說明只用 owner 種類與 id，任何角材都一樣；`references.timbers[].geometry` 已有 length／A／B，但這裡沒用 |

- **A 與 B 是不同根因**：修好 bbox（A）不會讓面 1 看到角材，也不會打開進入鈕；修好 B 也不會改卡片尺寸。
- **A、B、C 的原生資料都完整**：`panel-fill-read` 有派生宿主的有效區域（外接 `[266,244,4006,3545]`）；`references`／`objects.timbers` 有 53 支角材、真 surface 2；`panel-fill-read` 的鋪排 1 有 `threshold {parameterId 1, fieldId 1}`。缺的是**橋接層輸出**（A、C）與**前端導覽**（B），不是生成或保存。
- 載入同一份場景的全新 bridge 行程（等同原生冷開）得到相同錯誤值，所以這些錯誤值不是 session 暫存狀態造成的。
- B 也解釋 R02 PF-4A L4 的「發現 2」（主格建立後面內看不到）：from-fill 主格同樣掛在派生宿主（`grid 1 on 2 from-fill 1`），被 `app.js:4737` 濾掉。本次只在原生資料與 R03 場景確認，沒有另走 PF-4A 的 UI。

## 1. UI 重現（只經 UI）

- T6 當時的服務：`scripts/serve-wt.sh /tmp/wt 18891 $TMPDIR/fb`（沿用 `evidence/l4-cloud-20261122r03a/scripts/serve-wt.sh`：非 root、`ulimit -s 16384`、`LANG=C.UTF-8`、Node v24.22.3、回報目錄在 `$TMPDIR`）；`start_local.py --build-only` 建出 core／bridge／model-base 後 `start_local.py --port 18891`。
- `runtime_version.py --probe 18891`：`version b4814c2e…1f5c`、`fresh:true`、root `/tmp/wt`、pid 3238、session `69c337ca…`（`ui-run/runtime-probe.json`）。
- 瀏覽器：Google Chrome 158.0.8127.36（`/usr/bin/google-chrome`，headless、`--no-sandbox`），playwright-core 驅動，視窗 1400×900，新 profile。
- 腳本 `scripts/walk_repro.js`（由 #449 的 `walk_r03a.js` 第一階段刪減而成；`lib.js` 只改預設 port、`ui.js` 原樣複製）。幾何操作走 UI。量測透過 `page.evaluate` 讀畫面、送唯讀查詢、讀前端變數；但 `lib.js` 的 `noPickers()` 另用 `Object.defineProperty` 把頁面的 `showSaveFilePicker`、`showOpenFilePicker` 設為 `undefined`。另存走下載、對照組開檔走檔案輸入（Playwright `filechooser.setFiles`），不代表測過瀏覽器預設或 OS 原生選檔器。
- 和 #449 腳本的差異：基底版面左側多了工具列，原本的拖曳起點 (400,250) 落在工具列上，改為 (700,300)。另外只走主路徑，不走取消、可讀性與拒絕例。

操作路徑：檔案 → 新專案 → 工具列「矩形面」拖出 → 右欄「外環邊 · 尺寸確認」打 3740／3301 → 放置原點 0／0／2500、u +x、v +y → 雙擊面卡進面 → 屬性 → 面設定… → 完成面／骨架… → 面內工作切「平釘天花骨架（政策 A 固定治具）」（`modePath finish → framing → framing-fixed`）→「準備板材來源」在工程規格建 915×1830×6 面材 → 「獨立建立 8 mm 門檻 X」→ 保存 v2 配方（915／1830／2／27／33／367、左上、板長沿 v）→ 明選框架「放置面 1」、板材、X、勾 RC →「預覽整組骨架」→「確認骨架（一筆歷史）」→ 關閉 → 一般畫面（物件畫布、選宿主「承載面 2」、清單雙擊宿主、面 1「進入面內工作區」、三視圖點角材 3）→ 檔案 → 另存新檔…（`ui-run/r03-fixed.gcanvas`）→ 檔案 → 匯出場景檔…（`ui-run/r03-fixed.export.scene`）。

原始輸出（`ui-run/walk_repro.log`，全文）：

```
STEP 1-rect {"lines":["boundary 1 outline 266,244 4006,244 4006,3545 266,3545","placement 1 on boundary 1 origin 0 0 2500 u +x v +y"]}
STEP 6-preview {"head":"候選 53 支 · 確認前未寫入"}
PASS PREVIEW_53 
STEP 7-confirm {"status":"骨架已整筆確認為一般正式物件；配方不擁有物件，冷開不重新搜尋。","undoDelta":1,"kinds":{"spec":8,"requires":1,"finish-surface":1,"panel-fill":1,"derived-placement":1,"grid":1,"timber":53,"guide":8,"place":53,"#":53,"canvas-pos":1}}
PASS CONFIRM_ONE_HISTORY_53_TIMBERS 
PASS VIEW_ZERO_WRITE 
PASS SOURCES_READ_ZERO_WRITE 
PASS SAVE_EXPORT_ZERO_WRITE 
STEP 9-save {"gcanvas":[12182,"a10f6fa81c3dc5dfe8923c0542f74f62465f824bdbe1b0eade0c9e97840df461"],"exportScene":[10323,"44268b235b12201b874dd78bf784909af847de210273e57d4bede4dd8c967597"],"dumpScene":"44268b235b12201b874dd78bf784909af847de210273e57d4bede4dd8c967597"}
SUMMARY 5 / 5 ALL PASS
```

結束碼 0。上方 `SAVE_EXPORT_ZERO_WRITE` 是舊日誌的檢查名，**只斷言確認後與另存、匯出後的 `sceneSha` 相等**；修正版改名 `SAVE_EXPORT_SCENE_HASH_UNCHANGED`，沿用同一個場景斷言。兩個時間點之間還包含一般畫面走查與唯讀查詢。

| 比對對象 | 既有收據支持的結果 |
|---|---|
| 場景內容 | 確認後 dump、匯出的 `.scene`、另存 `.gcanvas` 內的 `world.scene` 逐 byte 相同，SHA-256 `44268b23…7597`。`.gcanvas` 是另一個檔案，整包 SHA-256 是 `a10f6fa8…f461`。 |
| 身分帳、修訂與歷史深度 | `ui-run/walk_repro.result.json` 的 `checks.SAVE_EXPORT_ZERO_WRITE.detail` 是 `ui.js` 的 `diff`；`identitySha`、`revision`、`undo`／`redo` 深度和 `dirty` 的讀值未列差異。深度相同不代表末筆內容相同。 |
| 末筆復原歷史 | 同一個 `detail` **有** `lastUndoSha`：`b4e16f78…a47c5` → `e60a6f80…0eb9d`。這是末筆 `undo` 序列化字串前 4000 個字元的雜湊，不是整個歷史堆疊的雜湊。 |

差異可能來自另存時更新了歷史項目所引用的專案狀態：`reference-workspace.js` 的 `saveProjectFile()` 在下載路徑會設 `downloaded` 與 `provenance.lastDownloadAt`。這是程式碼線索，**不是已查證的原因**：收據未保留末筆序列化前後原文，另存與匯出之間也沒有檢查點，無法判定是哪個欄位或哪一步造成差異。因此不能稱為「零寫入」。

UI 上讀到的錯誤值（`ui-run/walk_repro.result.json` 的 `view`，截圖在 `ui-run/screens/`）：

| 畫面 | 讀到的值 |
|---|---|
| 宿主卡（`R-V-2-host-selected.jpg`） | `承載面 2 · 自帶矩形 · 無邊界 · 無邊界 · 1×1 mm · 4 頂點` |
| 宿主檢查器 | `外框尺寸 0 × 0 mm`；`#inspEnter` `disabled:true`、title `placement 面沒有邊界可編輯` |
| 左欄參數列／卡 | `鋪排承接門檻 · 1 個欄位 · 0 處使用`；`ParameterUI.usage(1)` = `[]` |
| 面 1 面內（`R-V-3-face1.jpg`） | `feSid(1)=1`、`fe.timbers.length=0`、0 個 `t:` 命中點，左欄「角材 · 尚無角材 · 設定並放置」 |
| 物件畫布（`R-V-1-object-canvas.jpg`） | 0 個角材元素 |
| 三視圖（`R-V-4-three-view.jpg`） | 53 個 timber owner；點角材 3，`#v3PickInfo` = `角材 3` |

同一時間的唯讀查詢（`sources`）：`objects.faces` placement 2 `bbox [0,0,0,0]`；`surfaces` placement 2 `boundary 0`；`references` 角材 `{2: 53}`、網格 `{2: 1}`；`objects.parameterUses` `[]`；`panel-fill-read` 派生宿主 2 的 `components[0].outline` 是 `(266,244)–(4006,3545)`，鋪排 1 `threshold {parameterId 1, fieldId 1}`，派生宿主 `h` 是字面值 33。

### 對照組（一般承載面，只經 UI）

`scripts/walk_control.js`：檔案 → 開啟場景檔…（repo 根目錄 `demo-two-timbers.scene`）→ 面 1「進入面內工作區」。原始輸出（`ui-control/walk_control.log`）：

```
{"objectCanvasTimberElements":0,"face1Sid":1,"face1FeTimbers":5,"face1TimberHits":5,"readOnly":true}
```

結束碼 0。一般宿主的角材在面內看得到（5 支），但物件畫布同樣是 0 → S4 不是派生宿主造成的。

## 2. 不經 UI 的只讀診斷

- `minimal-derived-host.scene`（19 行、1792 B、SHA-256 `c1bcbbc2031ea7e7af2641e47f667aa8aecff1bbf4a79e0848d5459aac6b69e2`）：由 `scripts/make_minimal.py` 從 UI 匯出的場景**只刪行**得到（刪角材 2–53 與其 place、R18 註解、記號用 spec／guide），不新增也不改寫任何一行。保留角材 1（邊界材，`place 1 on 2 at-face key-hex… between …`）。
- `scripts/diag_derived_host.py`：每個場景各起一支新的 bridge 子行程，`loadfile` 後只送 `dump`、`objects`、`surfaces`、`references`、`panel-fill-read`、`dump`，並要求前後 dump 逐字相同；用與 app.js／parameters.js 相同的運算式重算 UI 值；程式位置以原文片段搜尋得出（找不到就標 MISSING）；`--ui-result` 時與真 Chromium 讀到的值逐項比對。

以下是 T19 的歷史複查命令（在 repo 根目錄執行，`BRIDGE` 指向 `start_local.py --build-only` 建出的 bridge，`WT` 指向對應原始碼的工作樹）。輸出放到新目錄，避免覆寫 T6 收據。T19 新增 `--t6-cases`；舊收據的 `ok` 沒有這項檢查。18-9 新版不接受缺少格式、案例與路徑欄位的舊 UI 收據；新版用法見末節，不能用此命令事後認證 T6 原件。

```sh
out=$(mktemp -d)
python3 -I evidence/diag-derived-host-20261126/scripts/make_minimal.py \
  evidence/diag-derived-host-20261126/ui-run/r03-fixed.export.scene "$out/minimal-derived-host.scene"
python3 -I evidence/diag-derived-host-20261126/scripts/diag_derived_host.py --bridge "$BRIDGE" --repo "$WT" --t6-cases \
  --ui-result evidence/diag-derived-host-20261126/ui-run/walk_repro.result.json \
  --ui-scene evidence/diag-derived-host-20261126/ui-run/r03-fixed.export.scene \
  evidence/diag-derived-host-20261126/ui-run/r03-fixed.export.scene \
  "$out/minimal-derived-host.scene" demo-two-timbers.scene > "$out/diag-output.json"
```

`make_minimal.py` 輸出：`ui-run/r03-fixed.export.scene: 192 lines -> minimal-derived-host.scene: 19 lines`。
`diag_derived_host.py` 結束碼 0，`"ok": true`；完整輸出是 `diag-output.json`。摘錄（每個場景的原生欄位）：

```
ui-run/r03-fixed.export.scene  readOnly true
  objects.faces  [{"kind":"boundary","id":1,"bbox":[266,244,4006,3545]},{"kind":"placement","id":2,"bbox":[0,0,0,0]}]
  surfaces       [{"id":1,"boundary":1},{"id":2,"boundary":0}]
  references     timbers {2: 53}  grids {2: 1}
  objects.parameterUses []   panelFillRefs [{"id":1,"threshold":{"fieldId":1,"parameterId":1}}]
  derivedPlacements [{"id":2,"definition":{"fillId":1,"h":33,"id":2},"componentBboxes":[[266,244,4006,3545]]}]
minimal-derived-host.scene     readOnly true
  objects.faces  [{"kind":"boundary","id":1,"bbox":[266,244,4006,3545]},{"kind":"placement","id":2,"bbox":[0,0,0,0]}]
  surfaces       [{"id":1,"boundary":1},{"id":2,"boundary":0}]
  references     timbers {2: 1}  grids {2: 1}
  objects.parameterUses []   panelFillRefs [{"id":1,"threshold":{"fieldId":1,"parameterId":1}}]
  derivedPlacements [{"id":2,"definition":{"fillId":1,"h":33,"id":2},"componentBboxes":[[266,244,4006,3545]]}]
demo-two-timbers.scene（對照）  readOnly true
  objects.faces  [{"kind":"boundary","id":1,"bbox":[0,0,4000,3000]}]
  surfaces       [{"id":1,"boundary":1}]   references timbers {1: 5}
```

重算的 UI 值（兩份 R03 場景相同；最小場景角材數為 1）：S1 `1×1 mm`（真外接 `[266,244,4006,3545]`）、S2 `0 × 0 mm`、S3 `feSid 1`、面內角材 0、網格 0（別處：surface 2）、S5 `0`（真引用：鋪排 1 threshold）、S4 0、S6 停用、S7 `角材 <id>`。對照組 S3 面內角材 5。

與 UI 實讀逐項比對（`diag-output.json` 的 `uiComparison`，全部 true）：S1 卡片文字含 `1×1 mm` 與副標、S2 檢查器含 `外框尺寸\n0 × 0 mm`、S3 feSid 1＝1、角材 0＝0 且左欄「尚無角材」、S4 0、S5 `0 處使用`＝`usage(1).length`、S6 停用、S7 `角材 3`。

`sourceLocations`（片段搜尋結果，皆唯一命中）：`current_geometry.c:332`（rect 只在 boundary_id==0 時有效的註解）、`:341`（`derived_fill_id`）、`derived_placements.inc:15`、`web_bridge.c:847`／`860`／`669`／`930`、`parameter_bridge.inc:6`、`parameters.inc:556`、`app.js:2537`／`2308`／`2322`／`2352`／`2379`／`10025`／`10089`／`3318`／`4733`／`4737`／`1105`／`9857`、`parameters.js:53`／`57`／`69`。

## 3. 各畫面的取值路徑

1. **物件畫布卡片／檢查器尺寸**：`renderObjects`（`app.js:2515`）→ `api("objects")` → `oc.faces`。bridge `cmd_objects` 在 placement 迴圈（`web_bridge.c:847-860`）只略過 `boundary_id!=0`，然後用 `p->rect` 當 bbox。派生宿主（`derived_fill_id!=0`）的 `rect` 在 `app_dp_write`（`derived_placements.inc:15`）寫入時就是 0；它的有效區域在 `components[]`。同一個函式後半段算角材屬性時用了 `placement_effective_boundary`（`current_geometry.c:413-425`），那個函式會處理派生宿主，但 faces 這段沒有用它。`cmd_surfaces` 也一樣，只輸出 `boundary`（0），沒有派生標記或來源。
2. **面內角材／網格**：`enterFocus('face', 1)` → `feLoadGuides`（`app.js:4719`）→ `feSid(1)`（`app.js:3315-3319`：只認 `boundary===bid` 的 placement）→ `references` 依 `geometry.surface===sid` 過濾（`app.js:4733`）、網格依 `surface===sid` 過濾（`4737`）。派生宿主和來源面在前端沒有關聯資料，派生宿主本身又不能當面開啟（`app.js:10089`、`9887`、`10243`；`enterFocus` 的 face 分支也要求 `boundary <id>` 成功，`app.js:2936-2943`）。
3. **參數「N 處使用」**：`parameters.js:69` 卡片與 `app.js:9857` 左欄都用 `ParameterUI.usage(id).length`。`usage()`（`parameters.js:53-58`）＝參數卡互引＋`oc.gridSystems` 的 parameterRefs＋`oc.parameterUses`。`oc.parameterUses` 只來自 `json_parameter_uses`（`parameter_bridge.inc:6-48`），它列：工程綁定（角材／網格 A、B）、組構配置槽位、參考線／基準面運算式、網格系統卡片引用。核心 `parameter_uses`（`parameters.inc:503-566`）另外還列：網格系統軸參數（前端用 gridSystems 補了）、非系統網格應用的軸參數（`parameters.inc:547`）、**panel-fill gap／stagger／threshold（`550-557`）**、斷面輪廓成員與跑段（`558-565`）。後三類在 UI 端都沒有來源。這段只依程式碼閱讀，本次只實測了 panel-fill threshold。
4. **物件畫布上的角材**：沒有取值路徑。三個繪製函式都不引用 timber，`renderObjects` 也沒有讀 `objects.timbers`（`objects.timbers` 只有 id／surface／role 等屬性，沒有幾何）。
5. **三視圖選取說明**：`pickAt`（`app.js:1097-1105`）只用 `target.root.kind/id` 組字串。

## 4. 對照 ChatGPT 工作包 A 設計（issue #205 留言 7169635026）

逐列核對它在「各畫面的資料路徑」表的根因說法：

| 它的說法 | 核對 |
|---|---|
| 宿主卡 1×1、檢查器 0×0：`cmd_objects` 把 `boundary_id==0` 一律當自帶 rect，讀到零 rect；卡片 `Math.max(1,…)`、檢查器直接相減；同一漏讀 | **正確**。補充：零 rect 的來源是 `derived_placements.inc:15`；同一函式的 timbers 段已用 `placement_effective_boundary`，faces 段沒有 |
| 物件畫布沒有骨架：卡片沒有繪製宿主上角材的路徑，不能靠修 bbox 補出 | **正確**。補充：一般承載面也一樣（對照組實跑 0 個元素），所以這是一般畫面本來就沒有的功能，不是派生宿主的缺陷；要不要做是需求與設計問題（它放在 A2，合理） |
| 來源面面內沒有骨架／PF-4A 主格：`feSurf` 只找 `boundary==bid` 的普通 placement，再按 sid 過濾 | **正確**（`app.js:3318`、`4733`、`4737`；R03 場景實測網格也被濾掉） |
| 派生卡無面內入口：雙擊／清單／檢查器對 placement 一律拒絕 | **正確**（`app.js:10089`、`9887`、`10243`）。UI 實測只確認檢查器按鈕停用；清單雙擊的狀態訊息本次沒讀到（腳本只讀 `role=status` 元素），以原始碼為據 |
| X「0 處使用」：`json_parameter_uses` 沒列 panel-fill；核心 `parameter_uses` 已有 gap／stagger／threshold；派生宿主 h 的 `ENG_PARAMETER` 不在 engineering.bindings，同樣漏列 | **前兩點正確**（`parameters.inc:550-557`）。h 那點依程式碼成立（`derived_placement.c:17-18` 允許 h 是參數來源；`json_parameter_uses` 沒有掃 `finish_surfaces.hosts`），但 R03 的 h 是字面值 33，**本次沒有實測**。另外，核心 `parameter_uses` 也沒有掃派生宿主 h；刪除參數欄位時有沒有別的守門會擋，本次未查 |
| 選角材只有「角材 N」：選取描述沒有共用的角材尺寸摘要 | **正確**（`app.js:1105`），而且所有角材都一樣，不限派生宿主 |
| R03 預覽表 3247 折行：獨立元件 CSS | 不在本次範圍，未核對 |

整體判斷：它把六個症狀分成「bbox 漏讀」「面內導覽」「參數清單」與「本來沒有的呈現功能」，與本次實跑一致，沒有發現說錯的根因。要補的只有：S4、S7 在一般宿主上也成立；`json_parameter_uses` 和核心清單之間還差非系統網格應用與斷面輪廓兩類（依程式碼閱讀，未實測）。

## 建議（最小修正方向，給工作包 A 參考）

1. **A（S1、S2）**：只改 bridge 輸出。`cmd_objects` 的 placement 迴圈遇到 `derived_fill_id!=0` 時，bbox 改由 `components[].outline` 的聯集求得（與 `panel-fill-read` 的 derived components 同一份資料），並另外輸出派生標記（例如 `derivedFillId`）；`components` 為空時明確輸出空範圍，不要給 `[0,0,0,0]`。前端卡片副標（`app.js:2322`）、清單（`app.js:9821`）、三視圖標籤（`app.js:1015`、`1105`）依這個標記改用「派生宿主」字樣。這一項不需要動核心資料或場景格式。
2. **C（S5）**：`json_parameter_uses` 補一段 panel-fill 迴圈（照 `parameters.inc:550-557` 的三個欄位），canvasTargets 指向來源面（fill → finish-surface → boundary）或派生宿主；h 為參數來源時也算一處。長期較好的做法是讓 JSON 由核心的同一份列舉產生，避免兩份清單再分歧（非系統網格應用、斷面輪廓目前也只在核心那份）。
3. **B（S3、S6）**：這不是一行修得好的 bug。前端需要知道「面 1 的鋪排 1 產生了派生宿主 2」：`surfaces`（或 `objects`）帶出派生宿主的 `derivedFillId` 與來源 boundary id；面 1 面內至少要能列出／切換到派生宿主上的角材與主格，或提供以 placement id 開的唯讀派生宿主工作區。不可以把角材搬回 placement 1、不可以把 placement 2 改成普通 rect、不可以讓 `feSurf` 把兩個 id 當同一個（D4／R41 的 typed 宿主語意要保留）。這需要畫面設計，適合放在 A2。
4. **D（S4、S7）**：不屬於派生宿主修正。若需求要求「物件畫布看得到角材」，那是新的呈現功能；三視圖說明可以直接用 `references.timbers[].geometry` 的 length／A／B。建議在需求帳把這兩項和派生宿主缺口分開記，以免修了 A 之後仍被當成同一缺口未修。

## T19／T31：如何安全啟停與走查

舊啟動腳本在建置前依命令列片段停服務，可能誤停同帳號的其他工作；沒有證據可判定 T6 當時是否誤停。修正版不用名稱或埠號找行程，也不沿用已占用的埠。從 repo 根目錄執行；需要非 root、Node 24、可載入的 `playwright`、Chrome 與支援 pidfd 的 Linux。`WT` 指向要走查的工作樹，`TMPDIR` 指向暫存目錄。

```sh
(
  set -eu
  run=$(mktemp -d "${TMPDIR:?}/t6.XXXXXX")
  scripts=evidence/diag-derived-host-20261126/scripts
  export GEOMETRY_FEEDBACK_DIR="$run/fb"   # 必須是本次啟動的新目錄
  "$scripts/serve-wt.sh" "$WT" 18891 "$GEOMETRY_FEEDBACK_DIR"
  trap '"$scripts/serve-wt.sh" --stop "$WT" 18891 "$GEOMETRY_FEEDBACK_DIR"' EXIT
  OUT="$run/repro" node "$scripts/walk_repro.js"
  OUT="$run/control" SCENE="$WT/demo-two-timbers.scene" node "$scripts/walk_control.js"
)
```

`scripts/owned_server.py` 從自己啟動的子行程取得 PID 和 `/proc` 啟動時間，記在私有的 `fb/server-pid.json`；`start_local.py` 會以同一 PID 換成 `serve.py`。停止時核對該次目錄、開機識別、工作樹、PID 的啟動時間與完整命令列，訊號只送給核對過的 pidfd。紀錄不在、PID 不在或身分不符都報錯，不改找別支行程。重跑請用新的回報目錄。

兩支走查共用 `lib.js` 的 `start()`。`APP_URL` 省略時取紀錄內的埠；若指定，只接受該埠的 `http://127.0.0.1` 或 `http://localhost` 首頁。分兩步核對：

1. 啟動器在 `--probe` 成功且 PID 符合子行程後，才把探測到的 `version` 與 `session` 寫回同一份私有紀錄。走查載入 App 前，只對目標做 `GET /runtime`（不跟隨重新導向）；要求 `geometry-runtime/1`、`fresh:true`，且 PID、根目錄、版本與 session 逐項相符。`/runtime` 不回報 Linux 啟動時間；同一 PID、同一工作樹重啟也會有新的服務 session。停止行程仍用原本的 `/proc` 啟動時間與 pidfd 核對。
2. 載入 App 後，再核對首頁沒有重新導向、網址正確，且實際文件回應的 `X-Geometry-Session`、`X-Geometry-Version` 與紀錄相符。任何一步缺件、失敗或不符即非 0 結束，不執行新專案或開場景。不可拿 T6 的 `runtime-probe.json` 或 T19 的舊行程紀錄代替本次啟動。

**T31 驗證範圍**：`test_serve_wt.py` 驗證啟動器留下識別欄位；`node --test scripts/test_walk_identity.js`（在本診斷目錄執行）用只有 `/runtime` 與空頁的本機服務區分「探測不符」和「探測相符、頁面不符」。兩支實際入口指定錯埠都以 2 結束。另以 `d21047a4` 的工作樹啟動專用服務，兩支走查輸出到全新暫存目錄：主組 `SUMMARY 5 / 5 ALL PASS`；對照組面 1 有 5 支、5 個命中點，`readOnly:true`。這是本次走查，不是 T6 歷史檔的來源證明。

## 未驗項

- **第二輪審查其餘界線**：T31 當時未修改 PR #459 的線上說明（2026-11-29 本機 Claude 已更新，見末節）。`--stop` 成功只驗到已核對的服務 PID 退出，未驗其 bridge 與暫存檔是否全數清理。當時三場景診斷的 `--ui-scene` 只按路徑選擇、未用 `exportSceneSha256` 綁定輸入，T31 未測錯配；18-9 的修正與隔離反例另列末節，不回填 T6 的歷史證據。兩項都不表示 T6 實際有殘留或配錯。
- **T19 啟停／走查**：啟停的隔離測試用暫存子行程模擬 `exec`，未啟動真實 T6 服務。未以新版腳本重建 bridge、重走三個場景或 Chrome UI，也未驗目前 main 或 CI。瀏覽器預設開／存檔路徑與末筆歷史改變的原因未驗。
- **三組場景的守門**：舊 `diag-output.json` 的總 `ok` 包含載入與前後 dump 相等，但 UI 比對只針對完整匯出場景。舊 `ok` 本身不保證最小場景仍有 1 支或對照組仍有 5 支。新版上述命令以 `--t6-cases` 要求完整／最小的派生宿主都是 2，各承載 53／1 支角材與 1 個網格；一般宿主是 1，承載 5 支、0 個網格、沒有派生宿主。任一不符則 `t6CasesMatch` 和總 `ok` 都為 false。本次僅拿舊數據核對這項判定，不是新的 bridge 查詢。
- **產物來源（審查 F，無法判定）**：T19 重算了庫內 `.gcanvas` 整包及場景 bytes；整包吻合走查收據，內含 `world.scene` 也與 `manifest.json` 的 `sceneHash` 相符。內容相符不證明歷史產物未被手改。9 張 JPEG 和封裝都在庫內，但沒有當次逐圖雜湊或另一份獨立原件；本次未解碼逐圖核畫面、未在 App 冷開封裝，也沒有第二份 bridge／UI 動態輸出佐證來源。
- **審查流程備註**：審查提到 PR #459 說明中有交付審查工作的文字；那不是走查證據或額外授權，T31 未變更 PR 說明，也未獨立核實原 T6 的外部工作分工。
- 復原／重做後、新程序＋新 profile 冷開後的一般畫面，本次沒有在 UI 重走。原生端的「冷開」只用全新 bridge 載入同一份場景（`diag_derived_host.py`）；#449 已記錄三次結果相同。
- 派生宿主 h 為參數來源、負座標、多分量、孔、空集合的派生宿主，都沒有場景，未實測。
- R02 PF-4A 的 UI 路徑（主格在面內看不到）只以同一根因推論，未走 UI。
- `json_parameter_uses` 缺非系統網格應用、斷面輪廓兩類引用，只依程式碼閱讀。
- 清單雙擊派生宿主的拒絕訊息文字未讀到（見第 4 節）。
- 1400 px 預覽表 3247 折行不在本次範圍。
- 只在 Linux headless Chrome 158 跑；Windows、實體手機未跑。

## 檔案

- `scripts/walk_repro.js`、`scripts/walk_control.js`：UI 重現與對照（Playwright API；本次以 `playwright-core` 加一個 `require('playwright')` 轉接殼執行，`NODE_PATH` 指到暫存目錄，未放進 repo）。
- `scripts/lib.js`（改自 #449）、`scripts/ui.js`（原樣）、`scripts/serve-wt.sh` 與 `scripts/owned_server.py`（T19 啟停入口與行程核對）、`scripts/test_serve_wt.py`（啟停隔離測試）。
- `scripts/make_minimal.py`、`scripts/diag_derived_host.py`：最小場景產生器與只讀診斷。
- `minimal-derived-host.scene`：最小場景。`diag-output.json`：診斷完整輸出。
- `ui-run/`：`runtime-probe.json`、`walk_repro.log`、`walk_repro.result.json`、`r03-fixed.gcanvas`（另存，12182 B，SHA-256 `a10f6fa8…f461`）、`r03-fixed.export.scene`（匯出，10323 B，SHA-256 `44268b23…7597`）、`r03-fixed.dump.scene`（確認後 dump，與匯出檔逐 byte 相同）、`screens/`。
- `ui-control/`：對照組 `walk_control.log`、`walk_control.result.json`、`screens/`。

## 給審查的索引（2026-11-29 本機 Claude 增補）

回應對抗審查 [7192825231](https://github.com/ZhiQiYang/geometry-axiom/pull/459#issuecomment-7192825231) 的 D、E、F 與「其他發現」1–2。只補說明，沒有改任何收據、腳本、截圖或場景檔。

**哪些檔是 T6 產出、推送後有沒有被改（F 的一部分）**

- T6 提交 `d9df8c5133e9fa7d1b60e00f824eb11962263ea5` 不是模型推的：API worker run [45675263251](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/45675263251) 的固定步驟「Check and push to a new branch」日誌記 `pushed d9df8c5133e9fa7d1b60e00f824eb11962263ea5 to apiworker/45675263251`（2026-11-25 18:45:30 UTC）。
- 該提交與受審 head `af9f8451fc2da8316a36dd58924ef414c999be81` 的 git 物件雜湊相同的有：`ui-run/`（樹 `099c867caeeaaa0679123ef3d3ff4aea9b50369b`）、`ui-control/`（樹 `783b944a0aed6ae6e1f476536a78bc3f3d040b06`）、`diag-output.json`（`04b922e294fcd9c89c6d08edf0e520c2fa461079`）、`minimal-derived-host.scene`（`2239b4532738610477c9b9de6b7c6d59a06f631b`）。所以 9 張 JPEG、`.gcanvas`、兩份場景、日誌、結果 JSON 與診斷輸出從 T6 推送後一個位元組都沒變。
- T6 之後改過的只有本 README 與 `scripts/` 下的檔：改 `diag_derived_host.py`、`lib.js`、`serve-wt.sh`、`walk_control.js`、`walk_repro.js`，新增 `owned_server.py`、`test_serve_wt.py`、`test_walk_identity.js`。因此庫內輸出是 **T6 版腳本**的輸出，不是現版腳本的輸出（同本檔第 6、8 行）。
- worker 執行期間（模型自己的那一步）有沒有手改輸出，repo 內沒有獨立紀錄（逐輸出雜湊沒有另存，run 的 artifact 已依流程刪除）；要排除只能由固定步驟重跑並由 workflow 記錄雜湊。

**D：截至 2026-11-29 的執行宣稱、各有沒有庫內原件（18-9 新修正另列末節）**

- 沒有先紅後綠、殺突變或具名撤回的宣稱。
- T6 的重現與對照：原件在 `ui-run/`、`ui-control/`、`diag-output.json`（上述 T6 推送的位元組）。
- 第 187 行 T31 的兩支隔離測試、錯埠以 2 結束、對 `d21047a4` 重跑走查得 `SUMMARY 5 / 5 ALL PASS` 與對照組 5 支：輸出寫在暫存目錄，**沒有提交進 repo**，只屬 T31 worker 報告（[#455 留言 7192398189](https://github.com/ZhiQiYang/geometry-axiom/issues/455#issuecomment-7192398189)）與本 README 的敘述，不作為本 PR 的收據；本 PR 的結論也不依賴它們。

**E：層級**

- 本 PR 不改 `需求帳.md`，不宣稱任何需求的層級變動；層級定義見 main 的 `需求帳.md`「層級定義」段（第 40–51 行；L4＝使用者在 App 裡用得到，須有經實際操作核對的 App 路徑）與 `AGENTS.md`。PF-4A 先前的 L4 走查與本診斷無關。

**2026-11-29 受審腳本的限制（「其他發現」1–2，18-9 修正見下一節）**

- 該版 `scripts/diag_derived_host.py` 的 `main()` 只以 `rep['scene'] == --ui-scene` 的路徑挑報告做 UI 比對，沒有用走查收據裡的匯出場景 SHA-256 核對實際載入的檔；路徑對但內容不同的場景也能通過。
- 同版 `compare_ui()` 的 S3 只比 `feSid`、面內角材數與「尚無角材」文字，沒有比網格數；`t6_cases_match()` 有核網格數（派生宿主 `{2: 1}`），但那是原生查詢，不是畫面值。T6 畫面上「尚無網格」的文字見 `ui-run/walk_repro.result.json`，不作獨立網格數的 UI 核對。

## 18-9：診斷輸入綁定與有限 UI 結論（2026-12-02）

承接 PR #459 `5c6c5672b1af40caee8a3d7a63b44242985989c0`；修正 [7323897847](https://github.com/ZhiQiYang/geometry-axiom/pull/459#issuecomment-7323897847) 的兩項漏驗。只修改本目錄的診斷／走查腳本、說明並新增隔離測試；T6 的 `ui-run/`、`ui-control/`、`diag-output.json`、最小場景原件不動。

### 新的輸入與結論契約

`walk_repro.js` 的新輸出宣告 `schema: geometry-derived-host-ui/1`、`case: r03-fixed-full`、`exportSceneFile: r03-fixed.export.scene`。檔名以該收據所在目錄為準；診斷要求 `--ui-scene` 正是這個檔案，且只出現在輸入清單一次。必須有合法的 SHA-256、整數 bytes 及全部既有 UI 子項的觀察欄位；缺欄、錯型別、未知格式、錯案例或錯路徑都以具名錯誤結束，不能把缺值當成 0 或成功。

診斷單次讀取場景 bytes，計算 hash／長度，寫入新建私有暫存目錄的 `input.scene`。bridge 只載這份快照；前後 dump 仍須相等，bridge 結束後刪除快照。輸出的 `scenes[].input` 記原來源路徑及實際載入內容的 bytes／SHA-256；收據不符即不做 UI 比較。即使原路徑在 bridge 啟動前被改寫，也不會改變已捕捉的載入內容。完整 UI 案例還須符合原生的 53 支、派生宿主 2 與主格；不能誤配最小或一般宿主案例。

UI 比對仍只核原有九個子項。輸出明寫 `okScope: native-diagnostics-and-declared-ui-subchecks`、`uiComplete: false`，並以 `uiUnverified` 的 `T6_UI_GRID_NOT_OBSERVED` 標明 S3 網格數未確認。`ok: true` 或 exit 0 只代表上述有限子項通過，沒有宣稱完整 S3、全部 UI、產品修復或 L4。未知的 `face1FeGrids` 額外欄位不會被當成新增核對通過。

T6 歷史收據沒有這三個新版身分欄位。新版會以 `T6_UI_RECEIPT_SCHEMA` 等錯誤拒絕，不替舊原件補造欄位、不把今日測試改稱 T6 重新實跑。要做新的完整配對，須以新版 `walk_repro.js` 在獨立輸出目錄重跑，保留原始輸出，再把該目錄的新版收據與匯出場景交給診斷。對應的 `$WT`、`$BRIDGE` 仍須是要重現歷史診斷的產品版本，不能拿現 main 的已修行為套成 T6 症狀；原生片段搜尋與三案例守門未放寬。

```sh
# 先依上面的歸屬核對流程啟動私人服務；NEW_OUT 必須是新目錄。
OUT="$NEW_OUT" node evidence/diag-derived-host-20261126/scripts/walk_repro.js
python3 -I evidence/diag-derived-host-20261126/scripts/diag_derived_host.py \
  --bridge "$BRIDGE" --repo "$WT" \
  --ui-result "$NEW_OUT/walk_repro.result.json" \
  --ui-scene "$NEW_OUT/r03-fixed.export.scene" \
  "$NEW_OUT/r03-fixed.export.scene" > "$NEW_OUT/diag-bound.json"
```

### 驗證範圍

`python3 -B evidence/diag-derived-host-20261126/scripts/test_diag_input_binding.py` 是隔離診斷測試。bridge 替身實際讀取 `diagnose()` 送出的 loadfile 路徑，但對變更前後檔案故意回同一份查詢摘要，因此可檢查摘要相同時 bytes 綁定仍有效。案例涵蓋正常配對、同長換 bytes、長度錯、不同目錄同名檔、錯案例／格式／路徑、重複／遺漏輸入、欄位缺失／錯型別、載入快照、案例原生計數及 UI 結論界線；既有 UI 不符與三案例不足仍失敗。

先紅後綠與具名撤回的完整 stdout、stderr、結束碼及補丁 hash 隨 18-9 交付附上；不在此手填衍生收據。這些測試沒有編譯或執行真 bridge，沒有重跑 Chromium、原始三案例、服務啟停、圖片目視、Windows 或 L5，也不證明歷史產物在首次推送前未被手改。新版走查的三個身分欄位只做語法核對，**未在 Chromium 實跑**。
