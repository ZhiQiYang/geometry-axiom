# PF-5 V1：明設完成面的雙層

> 2026-12-05 決策包第 10 題（H4-10）：兩份 fill 之間的交界診斷（共同邊、接觸維度、最小 L1 間隙、四種層組合交疊體積）在條文推不出，已拿掉。R41、I53 只定義單一 fill 的兩層；wire 不再有 `junctions`、`capacity`，`errors[]` 不再有 `finishes`。下文凡提到交界、pair、capacity 的段落是拿掉前的設計紀錄，不是現行契約。

本片對應 issue #476 工作包 V，以 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的 H4 前綴重建 #486 自有內容。來源 T 為 `52eab513036d694cad8601d9768774427053b337`，來源 P 為 `fc7aefa8a62e2433b635c79865b94c9eb2c347cb`；保留 #533 現行共用欄位，H4 的仲裁、PF-6、PF-4B 由各自前綴提供。未推送、未開 PR、未合併，不提升需求帳 R02 的 L 等級。設計推導見 [PF5-GEOMETRY-DESIGN.md](PF5-GEOMETRY-DESIGN.md)。

## H4 新增：從真保存空間面一次取值建立完成面

> 2026-12-11 依 D41a 重做（`公理層.md:865–877`、I52a :1887–1893）。停用前的「複製為獨立面」做法與 562-2 的模型框架預填已拿掉，差異見 BACKLOG「H4-9 依 D41a 重做」第一片與第二片。

App 路徑：空間模型 → 04 核對預覽結果 → 展開「核對各面」→ 實際邊界面那一列的「完成面與鋪排…」（原位置；能力 `saved-space-finish-copy/1` 未宣告時不呈現）。

1. 來源只由伺服器取得：`/space-finish-copy/read` 先重播保存定義（D63／I31），再取用途為實際邊界的生成面。面板寫出模型 id 與此版的輸入／結果指紋、面鍵、來源框架與環數，選取來源不寫 World。
2. 明選：名稱、邊界分類、外環與孔環逐邊 fixity、結構側 s、退縮距離 d。d 是整數 mm，可明填 0；留空不預設，預覽直接拒絕。d 與每個來源／新面頂點的世界座標都要在 D1 範圍內。
3. 預覽：`/space-finish-copy/preview` 由伺服器重建核對後交原生候選。面板寫出退縮方向與距離、O_s 與 O_t、將新建的邊界／普通承載面／完成面 id，並寫明確認後不隨模型變動。預覽、取消、拒絕、過期都不寫入。轉接或原生拒絕時，面板顯示拒絕原因（伺服器回覆的 `message`，由既有診斷的訊息、條文與代碼組成）。原生候選自己的拒絕句是英文：面板先用中文說原因，再附原碼與原句，例如「新面的原點、頂點或退縮距離超出可表示範圍（D1：±100,000,000 mm）（RANGE：I52a/D1: the target origin O_t is outside D1）」；原句已是中文或代碼不在對照表時原樣顯示。只收 D63 plan 模型；d 上限是 D1 的 100,000,000 mm，等於上限可接受。取值說明最多 64 筆（I52a 容量；最長的 ASCII id 配 D1 極值仍裝得下。id 上限以字元計，最長 id 全用 3-byte UTF-8 時通用功能附件上限會先在第 62 筆擋下）；已滿就不產生可確認候選。
4. 確認：同一 token 一筆原生歷史，建 D3＋普通 D4＋D41，兩面同一 O_t＝O_s−d·n（n＝s·N）；取值說明 `saved-space-finish-provenance/1` 在同一歷史步驟存成專案附件。預覽後若保存模型、專案、場景或工作階段改變，候選取消，不確認。確認回覆遺失時，用同一操作 id 取回結果，不重送。
5. 確認後直接進入新建的面，開啟完成面與鋪排表單；表單框架只從 World 讀。開啟前再核對一次 World（專案、工作階段、場景修訂、復原／重做深度與確認時相同）；不同就不依編號開啟，只寫「同一性未證明，請由場景自行選取」。之後照原有 PF 流程預覽與確認鋪排。
6. 既有完成面檢查器（面設定… → 完成面與鋪排）在該完成面下方唯讀顯示「取值說明（歷史，唯讀）」：來源模型 id 與輸入／結果指紋前 12 碼、生成面、退縮方向與 d、來源與新面框架、建立時的三個目標 id（寫明只是同編號，身分未證明）、「這是建立當時的歷史紀錄：新面不隨模型變動，也不表示目前與來源同步」，以及目前專案是否還有同 id 的模型（有也不核對是否為當時版本）。沒有新入口或按鈕；模型改了、刪了、另存再開都照樣顯示（D41a :877）。

存檔：有取值說明的專案用 `geometry-canvas/19` 並要求 `saved-space-finish-copy/1`；未知版本、欄位或能力拒絕載入。

測試：`tests/test_saved_space_finish_copy_native.py`（原生候選、轉接、HTTP 路由）、`tests/test_space_finish_provenance.js`（附件與存檔）、`tests/test_pf5_space_face.js`（真 renderer 與控制器）、`tests/test_pf5_space_face_intake.js`、`tests/test_pf5_space_face_native.py`（實際保存頂面走到既有完成面／鋪排）。具名撤回在 `tests/pf5_space_face_withdrawals.py`。

`evidence/stage1-main-20261202/scripts/walk_flow.js` 的 S4 仍是停用前的「複製」步驟，照預期走不到；改寫由維護方決定。

## 使用路徑與這片的範圍

沿既有「物件面 → 屬性 → 面設定… → 完成面／鋪排」輸入明示框架、結構側、固定面材版本、障礙集合及角材層厚來源。按原有預覽，結果區新增專案中已明設各鋪排的雙層；原確認／取消列繼續承接交易。沒有新的全域入口、第二個 PF 工作區或另一個確認交易。

結果包括：

- 每個 fill 的完成面身分、框架、結構側、t、h、原生板背宿主、全部層分量／孔及完整宿主邊鍵。
- 每個明選樑／柱的世界 AABB、局部投影、沿結構方向的區間，以及面材層／角材層各自裁切、接觸或通過。
- 俯視 X/Y、正視 X/Z、側視 Y/Z；每層近／遠面及連線均取 native 投影，保留孔與全部分量。三視圖是 PF 結果內的唯讀投影，沒有新增全域 WorkspaceView owner 或選取規則。

角材層是可用包絡，並非已放入的 D7 角材；它不證明支撐足夠、互不碰撞或結構安全。圖表不顯示兩份 fill 之間的交疊、間隙或接法（決策包第 10 題，H4-10）。沒有自動補側封、退讓、斜接或跨面共用角材。

## 物理量與權威

依 D41、I53、R41，`n=sN`，面材占 `[0,t]`，貼板角材可用層占 `[t,t+h]`。完成面的 `w=0` 是可見面；板背宿主是另一個身分，框架為 `(O+t·n,U,sV,n)`，座標為 `(u,sv)`。h 必須是明示來源，不能用完成面到 RC 樓板的距離補值；room／樑高也不能反推出唯一設計高度。

樑下、板下及側封各自有明示面與來源。兩層裁切沿用原生 `wood_pf_values`／`wood_pf_clip` 和既有 rebuilt host。包絡先依整個 F 求值，不能把排板 tiles 的面積相加代替它，因為板縫不等於整層可用包絡的洞。純接觸不裁，無 epsilon。

H4-10 後沒有面對診斷（決策包第 10 題）；spatial 只輸出上述已求得的每份 fill 有效區域及其投影，不重新求障礙裁切，也不生成新的施工規則。獨立 Python constructor／checker 不被產品 import，不共用裁切或 parser。產品測試只轉譯協定欄位，再逐值比 oracle 與獨立 checker；測例中的 section A 是顯式 oracle metadata，不冒稱 native 包絡求值器新建了 A 的產品欄位。

## 新增唯讀 wire：panel-fill-spatial/1

既有 `panel-fill-read` 回覆增加 `spatial`；既有 preview 增加 `spatial.before`／`spatial.after`。正式 `uiContract` 的既有定義、交易 revision、valid 與 completeForScope 守門繼續存在；spatial 不取代它們。

| 欄位 | 契約 |
|---|---|
| `schema`／`scope` | `panel-fill-spatial/1`／`diagnostic-envelope-only`。 |
| `complete`、`finishes`、`errors` | 完整性與有界診斷。每個 fill 一筆；同一完成面的多個 fill 仍保持各自身分。`errors[]` 為 `{fillId, code, message}`。不輸出 fill 之間的關係（決策包第 10 題）。 |
| `finishes[].id`／`finishId`／`hostId` | id 是 fill id，finishId 是正式完成面 id，hostId 是正式派生 placement id。不可混同。 |
| `frame`／`side`／`panelVersion`／`thickness`／`h` | 來源框架、結構側、固定材料版本及有效尺寸；不從名稱、世界 Z、畫布位置或其他面猜值。 |
| `panel`／`timber` | 完整層 interval、area、components。各 component 保留 outer、holes、world near／far 及三視 projections。 |
| `host` | 原生正式宿主定義、frame、h、完整 region 與 edges。邊鍵沿原 R41，不生成近似替代鍵。 |
| `obstacles` | 僅明選 typed refs；各自 projectedRect、normalInterval、footprintRelation、panel／timber 判定、world AABB 與三視投影。 |

mm、mm²、mm³ 及座標使用十進位整數字串，避免 JS 讀取面積／體積時先失去精度；有界身分、軸向與維度保持 JSON number。畫面保留原字串，圖形只投影／縮放，不重算裁切或判定交界。

沒有明示 h 時面材層仍可求，角材層／宿主明列 pending，不以 0 或預設截面代替。診斷達容量或整數表示界線時明列 unsupported／原因及 `complete:false`，不偽裝為空區域。這些是唯讀診斷的可表示性限制，不新增合法 World 的拒絕條件。malformed wire 或來源閉包不符時 UI 顯示診斷不可呈現；正式 preview／confirm 仍沿原交易裁判，不能以「空間診斷不完整」覆蓋 I55 的既有條件。

H4-10 後 wire 沒有 `capacity` 欄位（決策包第 10 題；`panel_fill_spatial_bridge.inc:255` 頂層只有 schema、scope、complete、selection、finishes、errors）。下表前五列是拿掉前的診斷上限，只留作紀錄；現行只剩最後一列。

| 欄位／界線 | 上限與失敗行為 |
|---|---|
| `rectanglesPerLayer` | 已拿掉（H4-10）。原為 4096，只限制面對診斷的正交分解。 |
| `sharedSegmentsPerPair` | 已拿掉（H4-10）。原為每對 fill 的共邊段數上限 4096；現行不輸出共邊。 |
| `geometryComparisonsPerPair` | 已拿掉（H4-10）。原為每對 fill 的比較次數上限 1000000；現行不做兩份 fill 的比較。 |
| `pairLoopVertices`／`pairHolesPerComponent` | 已拿掉（H4-10）。原為每對 fill 的 32／8 與 `SPATIAL_REGION_CAPACITY`。 |
| `volumeMax` | 已拿掉（H4-10）。原為每對 fill 交疊體積的上限與 `SPATIAL_VOLUME_CAPACITY`。 |
| D1 世界座標 | 所有近面／遠面頂點逐點驗原 D1 界線；超界整面為 `SPATIAL_COORD_CAPACITY`，不 clamp。 |

完整邊鍵先依原生 R41 求值與快取，確定成功才標完整；無法取得時整面為 `SPATIAL_EDGE_KEY_UNAVAILABLE`，不以 null 代替。H4-10 後沒有 pair，也沒有 `SPATIAL_SOURCE_UNAVAILABLE`（決策包第 10 題）。尚缺 h 的 pending 與上述 unsupported 不同：仍能輸出已確定的面材層，僅缺角材相關量。

## 三面與缺側封的精確見證

這些數值是測試輸入，沒有加入產品預設。room／樑底 2500、樑頂 3000、t=9、A=27、B=h=30 的顯式測例：

| 明設完成面 | 面材層面積 mm² | 角材層面積 mm² | 原因 |
|---|---:|---:|---|
| z=2600 | 8800 | 8800 | 兩層均與明選樑有正內部交集。 |
| z=2400 | 10000 | 10000 | 兩層均在樑下，沒有交集。 |
| z=2480 | 10000 | 8800 | 只有角材層進入樑；兩層不能合成同一個厚度區間。 |

另明選高面 z=2600、低面 z=2461 與側封 x=31：側封面材／角材層面積是 13900／3900 mm²；三面各自輸出單一 fill 的兩層，輸出沒有 `junctions`（`PF5_SIDE_CLOSURE_NO_PAIR_RELATION`）；原列的共同邊 100 mm、交疊 8100 mm³、最小 L1 間隙 139 mm 已隨 H4-10 拿掉（決策包第 10 題）。拿掉側封後只有兩面，不能自動產生第三面（`PF5_MISSING_SIDE_NOT_SYNTHESIZED`）。

## 保存、歷史與相容性

spatial 不進 World、dump、scene 或 gcanvas，也不新增 capability 寫入標記。read 零寫入；preview 的 before／after 各自從同一原生候選重算。取消、拒絕、過期不得修改正式定義或歷史；確認仍是一筆既有交易；undo／redo 與冷載入後由定義重算。舊檔沒有 fill 時回空集合，不暗建完成面，不改版本，不保存派生快取。

本機產品裁判會核對 read 的 dump／revision 不變、取消／拒絕／過期、確認／復原／重做、原生 dump 冷重播。原生冷重播不等於 Chromium 的正式 gcanvas 冷開；後者列為套用端未驗項。

## 與工作包 A、PF-6、PF-4B 的分工

A1 的真 bbox／empty／名稱／h 使用處及 I38，A2 的一般卡片縮圖／typed 唯讀導覽／來源面相關物件／選取尺寸都不在這片。這片不改 `app.js`、`workspace-view.js`、一般 owner 或物件卡，沒有依賴 A 的未合併檔案。一般畫布、面內與宿主卡的呈現列未驗，不因 PF 結果內可畫就宣稱已完成 A。

H4 的 PF-6 與 PF-4B 原生／App 在本片之前套用。共享的 `panel_fill_bridge.inc`、`panel-fill-adapter.js`、`panel-fill-workspace.js`、`index.html` 與 BACKLOG 以該實際前綴合流，保留 builder 候選 owner／確認路徑、快照 operation 與凍結來源；本片只移植 #486 自有變動，不帶入其歷史依賴的舊 PF-6／PF-4B。整合後須重跑這些共用路徑的測試。

## 六檔來源及沿用判定

來源分支 `openaiworker/45816012843`；歷史提交 `291ee64e90dd566c6a3c005ed72ac0e71f10f9dc`。worker 報告記載沒有建立獨立純 PF5 保存分支，另產生 tree `df609d8b54c8fc189313685c1809827f0c832c7c`。可用 `git show <commit>:<path>` 取回，不把 tree 當 branch。

| 檔案 | 原 blob | 本片處理 |
|---|---|---|
| `geometry-web/docs/PF5-GEOMETRY-DESIGN.md` | `751fc4d388cc869eb5db05b8ec3db7db32b53d5f` | 更新產品切片及正確的實際 HEAD 重現方式。 |
| `tests/pf5_geometry_check.py` | `4413b0c7d974e6eac4542a6d7963cafceadf2b90` | 原 bytes 沿用。 |
| `tests/pf5_geometry_mutations.py` | `7d45d299b73b6338b3d460e8c38a5cefa3107019` | 有界執行與指定 test／具名 AssertionError 判定；一般錯誤不算 kill。 |
| `tests/pf5_geometry_oracle.py` | `8291329895ad1341050dcbbdbfd2d52911ccca73` | 原 bytes 沿用。 |
| `tests/suites.d/py__test_pf5_geometry_oracle.json` | `86c01413d6b7f054353947bcffb88c0486890185` | 以現行官方 initializer 重建宣告，仍為 pending CI census／cost。 |
| `tests/test_pf5_geometry_oracle.py` | `bb8b726d408fbfb4767d70e7400eb2f55dbda776` | 原 bytes 沿用，另加產品 suite。 |

## 驗收分工與未驗項

T／P 分離，T 包含完整原 oracle 工具，正常編譯及建場後產品測試才紅在具名 `PF5_SPATIAL_ENTRY`。P 後逐值對兩層、全部分量／孔、明選障礙及宿主（面對關係已隨 H4-10 拿掉）；來源撤回須原檔／突變／恢復三次取得 `0/1/0`，只認指定測試的指定斷言。診斷腳本自己的 timeout／錯誤分類另有反例。

新 suite 使用原 native `--init-suite`；新 canvas `P1285` 使用原 `stage-module`，正式計數／成本不手填。套用端需跑真 Chromium 的 1400×900 與 390×844，量測並用原 import 工具採入，之後跑完整兩片；正式原生十二片、架構收據、其他既有守門照常要求。此文件不是量測收據，最新本機命令、結束碼與未驗項以 issue #128 最終交付索引為準。

### P1285 的兩個 viewport 預期

同一獨立段在 1400×900 與 390×844 各跑完整路徑。先正式 reload 等新 document ready，避免承繼舊段的單視圖／關閉圖層；建場只取 `newid` 的正式識別，受測輸入、預覽、取消、確認與導覽均由 CDP 真控制進入。T 的第一個產品紅點是進場成功後的 `PF5_BROWSER_NATIVE_SPATIAL_PRESENT <width>`。

| 情境 | 1400 與 390 都必須滿足的結果 |
|---|---|
| 新完成面 | frame／結構側及 h 尚未輸入時為空，不出現沒有來源的規格預設。 |
| z=2480／2491／2461／2600 | 面材／角材層面積分別 10000／8800、10000／8800、10000／10000、8800／8800；2491 的面材及 2461 的角材僅接觸樑，不裁。 |
| 明設高面／低面／側封 | 面積逐面為 3100／3100、3800／3800、13900／3900；wire 沒有 `junctions`，頁面沒有交界元素（`PF5_EXPLICIT_STEP_SINGLE_FILL_ONLY`，決策包第 10 題 H4-10）。 |
| 交易 | preview／cancel 的 dump、revision、project、history 不變；confirm 恰一筆既有歷史。 |
| PF 結果內三視圖 | 每張圖的所有 native path（全部分量／孔、近／遠面）逐值相符；寬與高各至少 180 px、整圖在裁切可見範圍內（量測容差 1 px）、中心可命中、文件不橫向溢位（容差 1 px）。記錄完整 `P1285_LAYOUT` 實測數字，不能只報成功。 |
| 既有全域三視圖 | 真入口顯示 front／side／bottom；全部 host polygon 的點多重集合逐圈相同，包含孔與重疊投影。step 樑 bounds 依序 `[40,-3000,60,-2500]`、`[0,-3000,100,-2500]`、`[40,0,60,100]`，畫布可命中。 |

不另寫 golden 產生器：沿現有 `Canvas section measurement` 與 `canvas_registry.js import-cost`，由真全綠 journal 產生本段精確計數／成本／來源 pin。候選 0／null 不是正式 golden；沒有手填例外或更動舊段 pin。本片七個新 suite（原 spatial／oracle／classifier／native 四個、頂面 Node／native 兩個及獨立進件一個）同樣經原 `Native suite measurement`／`native_registry.py --import-suite` 取得真計數／成本。詳細指令遵循 `tests/FRAGMENTED-REGISTRIES.md`，交付索引列出本片的確切名稱與套用步驟。

本環境不實跑 Chromium。三視圖在真 DOM 的可見性、hit target、手機捲動與正式 gcanvas 冷開仍待雲端實跑；不冒稱 L4。真頂面明示副本入口已依決策包第 10 題（H4-9）停用（`space-workspace.js:16`；`:838` 按鈕帶 `disabled`），不列待驗項，等 D41a 重做後再驗。一般 A 呈現、自動接法、骨架生成與結構安全不由 PF5 結果圖證明；頂面的 Node／native 測試仍核對保留未刪的複製控制器，入口停用另由 `H4_9_SPACE_FACE_ENTRY_DISABLED_UNTIL_D41A`（`tests/test_pf5_space_face.js`）核對，兩者都不代表入口可用。
