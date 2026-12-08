# 檢查器重畫特徵測具：覆蓋界線

這是測具設計與證據解讀表，不是已跑過的通過收據。實際結果以同一版測具在基底與候選程式各跑出的 `inspector-characterization.json`、原始 log 和差分檔為準。執行清單是 `inspector_scoped_runs.json`：27 個 family，各跑 1400×900 與 390×844，共 54 個獨立 Chromium／服務流程。

## 記錄與斷言

每個命名狀態都記錄所有窗格的 input、select、textarea（包含無 id、hidden、disabled 欄位），保留值、勾選、選項、文字選取範圍、焦點、窗格及內層捲動、details 展開狀態。每個 Document 有自己的窗格身分與 id map；同一窗格所有元素的重複 id 都會失敗，不把不同窗格的相同 id 判成重複。

- **公開重畫／同項目重選**：呼叫現有公開 renderer，或由 Playwright 點目前已保留的項目。每一次前後都要求 `getProjectState()` JSON、undo／redo 長度及 `featureAttachments` JSON 不變。值、焦點、捲動、details 的基底前後變化不被改寫成零；候選必須逐項重現同一變化。
- **`workflow-transition`**：前一個 modal 命名狀態之後保留只讀 observation handle，下一個既有命名狀態前收尾；最後一段在 context 關閉前 `flush`。兩端之間仍是原測具的 UI 操作，可能包含保存、確認、離開或換工作畫面。因此只記錄持久化差異，不對這類操作套「無寫入」斷言，也不聲稱它是同一草稿的純重畫。兩版本仍逐欄位比較相同 UI 流程的兩端。
- **實際替換證據**：`expectedCoverage` 只描述呼叫路徑；`reconstructionEvidence` 另記該窗格原有欄位數、實際 detached 欄位數、該窗格 child-list mutation，`coverage` 依實際證據分類。只改 status 或 renderer 提早返回，不能報整表單已重建。workflow 的欄位 detached 也可能來自離開畫面，不能轉稱同草稿重畫。
- MutationObserver 只記錄實際變化，沒有覆寫、包裝或替代產品 renderer。跨版本的嚴格差分包含欄位、焦點、捲動、details、renderer、操作類型和欄位節點是否 detached；mutation 的投遞批次／計數只作原始證據，沒有拿瀏覽器排程批次當功能契約。

## 逐工作畫面矩陣

| family | 工作畫面／窗格 | 真實路徑 | 可證明及限制 |
|---|---|---|---|
| `rooms` | 參考資料匯入 `referenceDialog` | 原有 `refApply` 確認→底圖工作畫面 transition | 匯入前後欄位與 focus／scroll 可比；它是接受來源與關閉 modal，不宣稱匯入草稿曾完整重建。 |
| `rooms` | main／face 的零房間候選、候選列表、審閱、暫存、恢復 | 當前 `renderInspector()`／`renderFaceInspector()`；原本的房間流程 | 包含空值、雙審閱區、已展開 details、重畫後原字串。欄位有無真正重建以 identity 證據判定。 |
| `unplaced` | 未放置面各頁籤、放置草稿 | `renderFaceInspector()` | 同一面窗格，逐欄位保存與還原，跨頁籤的原斷言保留。 |
| `face` | 已放置面、投影、參考線、單支角材 | `renderFaceInspector()` | 原頁籤、草稿值與返回狀態均被觀察。 |
| `grid` | 主網格、子網格、預覽與確認 | `renderFaceInspector()`；原有建立路徑 | 不直接替換 GridEditor／Subgrid 私有 renderer；由當前 App renderer 及原本 UI 驗證。 |
| `existingTimber` | 已有角材、複選、批次編輯 | `renderFaceInspector()` | 未輸入值、批次草稿、review、confirmed 逐項比較。 |
| `pair` | 雙邊界材、reference impact modal | `renderFaceInspector()`；真 `impact-confirm` transition | impact 是確認流程，不是純呈現。 |
| `section` | 斷面輪廓、角材、面材、未定位／進階／簡易定位拉伸件 | 每次原有 preview／confirm transition；確認完成後點同一 `spEditProfile`、`.active[data-sp-member]` 或 `.active[data-sp-run]` | 同項重選只在 clean、無預覽狀態做，保留同一已確認物件並走原 `choose→render→editor`。dirty 草稿靠原有預覽→確認流程，不用 open／型別切換清掉草稿。 |
| `section` | 斷面 3D | 原有 2D／3D、建模 UI transition | viewer／結果重建可觀察；不宣稱靜態來源輸入框被 3D 重畫替換。 |
| `models` | SpaceModel 空白、範例、來源、牆高編輯、模型庫 | `SpaceModelWorkspace.refresh()`；原有 preview／create／height-confirm transition | 公開 refresh 通常只重建模型庫及狀態，表單值仍受前後比較；完整來源表單重建未作無根據宣稱。 |
| `models` | 模型來源更新 `muDialog` | 原有 placement 選擇→preview→apply transition | 私有 choices／review renderer 真正執行；重選 placement 會清選擇，未拿它假裝同草稿純重畫。 |
| `legacySpace` | 空間平面工作區 | `renderSpaceInspector(目前 space 物件)` | 傳入 native snapshot 的 space 物件，非 id。新空容器等到 `oc.sel` 選到它才開始觀察，因為這是初始 canvas-pos 寫入結束後的既有完成訊號。 |
| `legacySpace` | 空間三視圖 | `WorkspaceView.redraw(WorkspaceView.activeScope())` | 真正重畫目前 space 投影並 syncControls；不把隱藏 main inspector 的重畫列作此畫面覆蓋。 |
| `legacySpace` | 六面盒、成員、柱、樑 modal | 原有確認／取消 UI transition | 這些表單通常是靜態 DOM，沒有同草稿完整 renderer；記錄原操作前後及關閉／返回影響，誠實標示沒有欄位替換時的證據。 |
| `placement` | 參考房間轉放置、面原點欄位 | `renderFaceInspector()`；既有下一步、頁籤及真正重建／提交操作 | 可直接觀察跨窗格同名 `place*` 的值與焦點；原本 visible-pane 焦點斷言沒有更動。 |
| `parameters` | main 參數編輯、usage／exchange | `renderInspector()` 走現有 `ParameterUI.render` | 空白、草稿、preview、confirm、展開狀態；若產品 renderer 保留原節點，報未重建而不偽造節點替換。 |
| `grids` | InfiniteGrid 來源、binding、規則 | 原有儲存→impact-confirm→已確認 transition | 公開 API 沒有同草稿完整 refresh；`openSystem/openBinding` 會重新建 session，故未用來假裝純重畫。確認後的原有完整 render 與動態子樹由 transition 留證。 |
| `engineering` | 工程材料、角材、做法、套用、交換 | `await EngineeringWorkspace.refresh()` | 現有 public `load(false)` 保留草稿，重建 `ewContent`；涵蓋每個原有 empty／draft／review／confirmed 狀態，仍守無寫入。details／scroll 的現有保留及任何焦點變化皆逐項比較。 |
| `assembly` | 組構規則／材料配置草稿、已發布項目 | 同 kind 唯一 fixture draft id 的 `[data-asm-draft]` 重選；原有發布 transition | 只在無預覽 draft 做，`flush` 必須內容相等而不寫；不以名稱推測 id，不關閉／重開工作區。已發布檢視由原有項目選擇重建。 |
| `generation` | 組構角材實例 | 同一 saved instance draft id 重選；原有 preview／confirm | 原生 session 不替換；讀取 kind 唯一性是前置條件，否則測具失敗。 |
| `repeatedBays` | 重複跨距實例 | 同一 saved instance draft id 重選；原有 preview／confirm | 暫存 range 控制的原 UI 重選後行為如實記錄，不補值掩蓋原有重設。 |
| `panelFill` | 面材填排 | `renderFaceInspector()` 走原 `PanelFillWorkspace.render` | 屬面 inspector，不是 modal；參數、review、confirmed 都逐項比較。 |
| `framing` | 骨架模板 | `renderFaceInspector()` 走原 `FramingWorkspace.render` | 保留既有 surface／material／threshold 草稿與原 UI 流程。 |
| `cutting` | 角材數量表 | `renderFaceInspector()` | 單位、排序與展開現況均記錄。 |
| `cutting` | 裁切設定、結果、剩料 | 原有 `cuttingSave`→settings-saved、calculate→result、addRemnant transition | `renderSettings` 私有；open 會以保存設定重建並丟掉未保存值，未拿它當純 refresh。保存是明確寫入；求解只重建 plan，新增餘料改 draft 並重建設定。 |
| `datums` | 共用基準 manager、基準來源導引 | 原有 spec／datum／attach／update submit transition | 私有 reload 會重建 options／列表；輸入框多為靜態。submit 可能寫入 native，故不是無寫入測試。 |
| `localGuide` | 本地參考線來源 editor、impact | 原有 apply→impact-confirm→重新開啟已確認來源 transition | 私有 editor 無同草稿 refresh；明列它是更新及重新開啟流程。 |
| `finiteGrid` | 舊有限網格與套用 | `renderInspector()`；原有 impact transition | 當前 pane 的真 GridSystemEditor path，原空白／raw／確認流程不變。 |
| `views` | project 與 space 三視圖顯示設定 | `WorkspaceView.redraw(WorkspaceView.activeScope())` | 正確 active scope 的公開 redraw；設定 input 多保留原節點，列表／畫面重畫按實證標示。 |
| `documents` | 文件庫、Markdown、PDF | 原有分類／搜尋、開啟文件、PDF 翻頁 UI transition | PDF 會重建 canvas／文字 details 並按原行為捲至頂部；這是翻頁流程，不冒充同頁草稿重畫。 |
| `documents` | 雙窗格案例與 session 筆記 | 1400 setup 的原 folder input 接受真資料夾，還原目標 viewport；點目前 `.doc-case-list-item[aria-current=true]` | 原 change handler 載入檔案；`showCase` 真重建兩 pane 控制與 note，筆記已由 input 存 session map。原本 details／scroll 重設保留為基底行為。390 寬匯入及原生目錄選擇器的開啟、取消與焦點回歸不在本輪覆蓋內。 |
| `scenarios` | 方案列表、分支、比較、採用；真 iframe App | 原有 capture／fork／compare／adopt transition；子 Document 走其真正 App renderer | 父／子 Document 分開 id map；不重新 open 清除 comparison。跨 iframe／切工作畫面只證明相同操作特徵，不稱同草稿純重畫。 |
| `rule-cases` | 有限規則案例工作台 | 採用表單修改完成後點同一 `[data-case-id][aria-current=true]`；原有 run／retain transition | `select→subscriber` 真重建 form／details。未採用的 DOM-only 草稿不插入重選，避免測具改壞原流程。 |
| `definition-import` | 定義匯入根選擇、空集合拒絕、映射預覽、確認 | 原有 preview／confirm transition | 私有 renderMap 真執行；未重新匯入來重置勾選。來源 assembly 表單另隨原發布流程記錄。 |

案例目錄輸入用 Playwright `locator.setInputFiles(bundle)` 定位原 `#documentsCaseHost .doc-case-root > input[type="file"][webkitdirectory]`，交入真實檔案並走原 change handler；沒有以 `page.evaluate` 假造 File、改 DOM 或回填 snapshot。390 寬案例只在資料建立階段切到 1400×900，等原 note 控制出現後，在 `finally` 還原 390×844，等原 App ready、viewport 與 dialog/note 控制確認後，才記錄 loaded、note、同案例重畫；1400 寬流程不切換。這仍驗證 390 寬實際兩窗格與筆記重畫，但 **不驗證 390 寬目錄匯入**；兩個尺寸的原生目錄選擇器開啟、取消與焦點回歸也未涵蓋。焦點照實記錄，不補回。

CI run `48036747067` 的 390 寬原件在 `fileChooser.setFiles` blocked；run `48040016570` attempts 1、2 改用原 input 的 `setInputFiles` 後仍在相同位置 timeout。三次原件都保留為失敗，不因本 setup 路徑而改判通過。原圖／trace 只證明 dialog 在等待期間關閉並回到 fileMenuBtn，沒有 cancel event 紀錄，所以不能把 bubbling cancel 或 viewport 限制定為已確診原因。新版只讀紀錄原 input 的 cancel/input/change、dialog close、focus 與 input 連接狀態，保存在 report.folderSetups；不 preventDefault、不發送事件，不改 handler，觀察 callback 為同步且觀察結果以 awaited handle 取得，讀取失敗照常使流程失敗。

## draftRevision 與同步點

本新增 helper、六個 diagnostic 流程及 54-run manifest 沒有指定 `draftRevision` 的數值、增量、是否持久化或是否產生 undo。純呈現守門比較的是同一次重畫前後的既有 project／history／attachment bytes，要求重畫自身不造成寫入；workflow transition 的持久化差異只記錄，沒有替尚未決定的 draftRevision 行為訂規則。

既有其他 R07 測試若斷言 draftRevision 或未改值同步的 undo 行為，必須另外列在本輪總報告中；這個矩陣不把它們當作已決定事項，也未改動其期待。

`legacySpace` 新建空間的等待曾只看 `oc.spaces`，但 `renderObjects` 先發布該陣列，稍後才保存初始 `canvas-pos`。現在使用 `objNewSpace` 的末步 `oc.sel` 已選到新空間作完成訊號。這是測具等待既有交易結束，無寫入斷言本身不放寬，也沒有加任意固定延遲。

## 觀察本身是否影響焦點／捲動

snapshot 只讀 DOM 值、selection、activeElement、details.open、scrollLeft／scrollTop、尺寸及 computed style，沒有 focus、click、scrollIntoView、value／open／scroll 指派或 dispatchEvent。幾何讀取可能讓瀏覽器結算原本待處理的 layout；兩次 rAF 也可能揭露先前尚未完成的 UI 工作，遇到差異需查原始操作的完成訊號，不以補值或放寬 gate 隱藏。`evaluateHandle` 只保留節點引用與觀察閉包，沒有在產品 global 上放回填狀態。新增純呈現探針的焦點／捲動變動來自真正的 renderer 或 UI 點擊，是要比較的產品行為。
