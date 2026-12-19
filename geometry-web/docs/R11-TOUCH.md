# R11 游標、長按、偏移準星與雙指互動

固定基底：`11eddfdb4d7b1f76aedfe001e084a3840790bedc`。整理日期：2026-11-15。

**狀態：設計沿已採納 L1；本次只交物件畫布觸控第一片候選補丁，未合併、真 CDP 驗收受阻。**
本文不把本地補丁記為 L2，不宣稱 L3／L4／L5，也不改寫 #352、#356 已有的桌面驗收。
空間平面圖／三視圖右鍵選單由進行中的 [PR #396](https://github.com/ZhiQiYang/geometry-axiom/pull/396) 承接；本片不重做。

**2026-12-11 補記：面內觸控切片在分支 `claude/r11-face-touch-1797026376`（L2，未合併）。**
物件畫布第一片已隨 #433／#450 進 main（層級見需求帳 R11 列）。面內切片沿同一 `touch-gestures.js`
與物件畫布 adapter 的接法，只多註冊 `#faceEditorViewport`；細節與證據見第 8.1 節。
偏移準星、空間平面圖與三視圖觸控不在這一片。

**2026-12-12 補記：空間平面圖與三視圖觸控切片在分支 `claude/r11-space-touch-1797032210`（L2，未合併）。**
疊在面內切片分支之上，只多註冊 `#spacePlanSvg`、`#cv`（專案三視圖）與 `#spaceProjSvg`（空間三視圖）；
長按開 #396 已有的 `#spaceCtxMenu`／`#viewCtxMenu` 的 sheet，細節與證據見第 8.2 節。偏移準星仍不在這一片。

## 1. 依據與範圍

行為沿 [issue #116 完整設計 6436046251](https://github.com/ZhiQiYang/geometry-axiom/issues/116#issuecomment-6436046251)
第 3.1–3.6、8 節，以及 [重用／批改 A 採納 6436163515](https://github.com/ZhiQiYang/geometry-axiom/issues/116#issuecomment-6436163515)。
`決策佇列.md` 已記 K-4、DP-11 長按時序、DP-32 就地動作與 2026-10-27 採納紀錄；
B 視覺、長按數值和同面普通角材 A 的範圍不重開選項。
原宿主契約見 [B 交接](ISSUE116-B-HANDOFF.md)、[K4 交接](ISSUE116-K4-HANDOFF.md)、
[H-116-TIMBER/1](H-116-TIMBER-1.md)、[DOM 契約](DOM-CONTRACT.md)。

[公理層](../../公理層.md) 的 D12、I8／I8a 保持原樣：畫布位置雖不參與幾何求值，仍屬 World；
正式修改只能經既有操作與候選，取消／失敗／過期不靠事後 undo 冒充零提交。
游標與手勢辨識不建立第二套座標、選取、幾何或原生提交權威。

| 項目 | 已有基礎 | 本次第一片 | 後續仍須接線／驗收 |
|---|---|---|---|
| 游標 v2 | 面內已有 v2 glyph、量測與 snap 顯示 | 重用既有長按環圖形，不重做游標系統 | 物件、空間、三視圖的完整 v2 typed hover 與六類標籤 |
| 觸控長按 | #352 的物件選單與共用 ContextMenuShell | 物件畫布長按進同一動作模型的 sheet；面內長按進既有 `#feCtxMenu` 的 sheet（2026-12-11 分支）；空間平面圖長按進 `#spaceCtxMenu`、三視圖長按進 `#viewCtxMenu` 的 sheet（2026-12-12 分支） | 實機確認（第 9 節） |
| 偏移準星 | `CursorV2.reticle` 圖形 | 不接精準幾何拖曳 | 56 CSS px 與 snap／候選／提交同點的真事件路徑 |
| 雙指 | 原畫布 camera 與單指工具 | 物件畫布兩指 pan／zoom、自己的暫態取消；面內兩指 pan／zoom，草稿／底圖／校準／RoomOutline 由各自 owner 取消（2026-12-11 分支）；專案三視圖兩指 pan／zoom，空間平面圖與空間三視圖只取消自己的暫態（2026-12-12 分支） | 實機確認（第 9 節） |

第一片只在 `connection.phase === 'ready' && oc.on && !oc.focus && !view3` 的
`#ocv`／畫布空白 `#canvasViewport` 接受手勢。連線未 ready（含離線）時不接手觸控，
保留既有 document 層 blocker。忙碌時的檢視選單沿原滑鼠守門；
單指正式工具同時檢查 DOWN 當下與重播時的 busy，辨識途中遇 busy 即取消自己的暫態，
不因忙碌稍後解除或較早攔到事件而繞過原封鎖。
表單、選單與其他互動控制項保有原來的輸入（空間平面圖的建立表單有一個例外，見第 6 節）；
其他工作區不因本片加上全域攔截而失去原工具。
物件畫布單指仍使用同一 `ocPointerDown`／`ocPointerMove`／`ocPointerUp` 路徑；
這些處理器不因滑鼠或觸控而各保存一份正式狀態。

## 2. 游標 v2 的完整行為

游標讀同一工作區、typed target、工具與既有命中結果，表達選取、拖曳、推拉、建立、平移。
意圖色同時配圖示與中文；量測由既有工具／模型取得，不自行重算一套幾何。
狀態改變展開說明 **1200ms** 後收成方塊；拒絕與忙碌狀態的原因持續可讀。
plain 模式的游標仍在原 client 熱點，不附長說明。
snap 標記畫在真正落點，對齊推斷線連回真正來源點，不能因圖示位移改寫放置錨點。

| 物件畫布命中 | 游標標籤 |
|---|---|
| `faces` | 物件面 |
| `v3-view` | 3D 檢視 |
| `space-plan` | 空間規劃 |
| `room-preview` | 房間 |
| `reference` | 參考圖 |
| 畫布空白 | 畫布 |

卡片內部空白、邊緣與子節點仍屬同一張卡，不隨 DOM 子節點換字。
面內選取工具顯示「面」，繪圖、角材、參考線等工具顯示「面 N」。
三視圖使用最後真實命中的 typed root；選取集合、第一張面、scene index 和 TimberFaceId
都不能冒充 D3 面 id。切工作區、revision 改變或目標消失就清除舊 hover 快取。

游標只表達目前工具，不切換或新增可寫工具。文字狀態、既有表單與鍵盤路徑仍可取得相同資訊；
裝飾用 SVG 不搶焦點，不以顏色或 hover 作為唯一可操作入口。

## 3. 單指長按與原滑鼠路徑

### 3.1 辨識時序

| 事件／條件 | 畫面與動作 | 對正式資料的限制 |
|---|---|---|
| 第一指 DOWN | 記錄原 client、typed target、工具、context／history 世代與本手勢快照 | 尚未判定時不先送建立／修改命令 |
| 持續 150ms，位移未超過 8 CSS px | 顯示長按進度環 | 不建物件、不增 history |
| 持續至 500ms，目標仍有效 | 進度環完成，對同一 target 開 sheet | 只開選單，不同時觸發原單擊 |
| 位移 >8 CSS px | 取消長按與環，接回原工具拖曳 | 保留原單指拖曳語意，不在稍後補開選單 |
| 未達長按的 tap／double tap | 沿原選取／建立／雙擊語意 | 依原工具，不以長按等待偷偷改成另一動作 |
| 長按後抬起 | 清觸控焦點與本手勢暫存，選單保持可操作 | 不補發 click 或建立 |
| 第二指加入 | 先取消／還原第一指自己的暫態，再進雙指 | 第二指所在卡片或工具不能開始另一筆單指動作 |

150／500ms 和 >8px 是既定 DP-11，不是新的偏好提案；12px 是移動取消驗收例。
select 工具的 150ms tap 只選取；其他工具仍依自己的單指語意。
例如後續面內角材 adapter 必須在同條件下與滑鼠送出逐字相同命令，包含 `at-line guide 2`。
不能為避免雙指誤放置，永久禁掉合法單指放置。

第一指保留 DOWN 當時的 typed 身分，不保存一個日後重新命中即可取代的 DOM 假權威。
按住期間重繪、卡片子節點移動或 overlay 出現，不得換成別的目標。
原生 revision、專案或操作世代失效後拒絕該 pin，不用當下新選取補位。
瀏覽器補發的 contextmenu 必須與已開啟的長按去重。

### 3.2 同一動作模型與 sheet

`CanvasContextMenu.captureTouchTarget(element, x, y)` 在 DOWN 保存 typed pin；
`openTouch(pin)` 沿同一 `stamp`／`current`、項目資格、`openingGeneration`、
nav／world 守門與執行入口開啟 `#canvasCtxMenu.fcm-sheet`。
選單顯示本身不建立；真正選項執行前仍重新核對原 pin 和當次開啟世代。
「在此建立」保留原 client 錨點，執行時才使用當下 transform，不能把開單時的舊世界座標寫回。

sheet 與桌面 card 共用標題、常用動作、搜尋、精簡清單、子選單、表單和原因區。
觸控呈現採原稿 **64px 常用動作方塊、至少 44px 清單列**；不可用項目仍有
`aria-disabled="true"`，點擊顯示既有 `.fcm-footer[role="status"]` 原因，不執行動作。
sheet 開啟不自動聚焦搜尋輸入、不因長按叫出軟鍵盤；使用者點搜尋時才沿正常輸入。
desktop card 的既有搜尋焦點與鍵盤流程保持。

原稿手機 frame 是 390×620 的示意，sheet 本身左右貼齊宿主、貼底、高度由內容決定；
不把示意 frame 當成產品固定寬高，也不另外發明 480px 上限。
原稿 B sheet 上方圓角 16px、常用方塊之間 6px、36×4px 的置中短 handle。
可用高度不足時內容需可捲動，搜尋、理由與動作均可達，不能產生水平捲軸。
視覺上的 handle 本身不宣稱新增向下滑關閉手勢。

## 4. 偏移準星

準星僅用於頂點拖曳、畫圖等精準定位。先保存 DOWN 命中的物件身分，跨過拖曳門檻後，
將手指 `{clientX, clientY}` 的候選落點改為 `{clientX, clientY - 56}`，單位為 **CSS px**；
再交該工作區既有 transform。不同 zoom／DPR 都維持螢幕上 56px，不將其當成 56mm。
snap、預覽、量測與最後提交必須使用同一候選點；不能只把準星畫高、實際仍提交手指下方。

tap、長按錨點、尚未跨過拖曳門檻的接觸，以及引用型角材放置不套此偏移。
不能因準星接近另一條線，就把原 DOWN 的具型別引用換成最近線。
啟用準星只更新候選，仍由原操作決定何時預覽及確認；第二指與取消回復自己的手勢快照。
鍵盤與無法精準拖曳的使用者沿已有數值表單、重畫數字＋方向鍵等路徑取得相同定義。

本片未將準星接入面內幾何事件；其圖形已存在不能算成此項交付或實機可用。

## 5. 雙指平移與縮放

第二指加入時，順序固定為 **停止長按 → 取消本手勢單指暫態 → 取得兩指相機基準 → pan／zoom**。
相機只沿既有 `panX`／`panY`／`zoom` 更新，不發幾何命令、不新增幾何 history。
第二指落在卡片上也不啟動該卡；剩一指後不補點選／拖曳提交。
全部手指抬起才允許下一個新 DOWN 開始單指動作，這是避免同一手勢被重新解讀的實作推論。

初始兩指距離為 `d0`、中點為 `m0`，目前距離／中點為 `d`／`m`；
使用比例 `d/d0` 縮放，並將原來位於 `m0` 的模型點移到 `m`。
中點與平移都先換算成同一宿主的 client 座標，縮放夾限後用實際比例計 pan，避免到邊界時漂移。
不合法或零距離不能產生非有限 camera 數值。

| 工作區 | 已定縮放範圍與驗收 | 本片狀態 |
|---|---|---|
| 物件畫布／面內 | 0.02..8；ratio 1.5±1%；中點誤差≤1px；平移 60±1px | 物件畫布已進 main；面內在 2026-12-11 分支，CDP 觸控 1400 px 通過 |
| 3D | 0.05..20；先取消本手勢的原生 history 群組 | 專案三視圖 `#cv` 在 2026-12-12 分支：參考線拖曳先送 `line history-abort`，再沿 `panX`／`panY`／`zoom` 縮放，起始 zoom 已出界時不被拉回 |
| 空間平面圖／空間三視圖 | 滑鼠也沒有平移縮放（視框固定貼合） | 2026-12-12 分支：第二指只取消本手勢暫態，其餘手指放到抬起，不新增相機 |
| 舊面內 zoom<0.02 | 縮小 k<1 不得被新下界抬高而反向放大 | 面內 adapter 的 `clampZoom` 以起始 zoom 為下界（2026-12-11 分支） |

後續工作區接入必須保有下列原始工具語意，不能只安裝共用 listener 就記完成：

| 工作區／工具 | 第二指的取消範圍 | 單指仍需保留 |
|---|---|---|
| 物件畫布卡片／矩形 | 回復本手勢的 card／rect 暫態及選取快照；不提交 D12 移動 | 原選取、double tap、卡片拖曳與矩形工具 |
| 面內選取／角材／參考線 | 不先 place；還原本次 edge／guide／候選操作 | 同條件滑鼠的命令、原前提與拒絕 |
| `fe.work`／繪圖草稿 | 回復 DOWN 前快照，保留草稿原有兩點 | 原新增點／拖曳及確認流程 |
| 底圖拖曳／校準 | `ulDrag` 回第一指前；`ulCalib` 回完整快照，不用 pop 猜點 | 原圖面定位與校準 |
| RoomOutline | 呼叫其 `cancelPointer`，只還原本次 owner | 不撤銷他人已確認操作 |
| 網格標籤／證據框選 | 各 owner 公開取消自己的 pointer 操作 | 原標籤拖曳／框選 |
| 空間平面圖 | 兩指不建柱／樑、清本次草稿 | tap 一柱、拖曳一樑與原生守門 |
| 三視圖參考線／面選取 | 參考線拖曳送 `line history-abort`；面選取回 DOWN 前的選取 | 原拾取、拖曳與 `history-begin`／`drag`／`history-end` 一組 |

純觸控仍保留 pan 工具與既有說明中的「雙指」提示；後續 K4 第 40 項優先於早期原稿的不設 pan 工具文字。
保留 H／空白暫時平移、可聚焦的＋／−／100% 按鈕，以及 F 顯示全部／1 回到 100% 等既有操作。
多指手勢不成為唯一檢視入口；本契約沒有聲稱已具純鍵盤方向鍵平移。

## 6. 取消、鍵盤與可及性

`pointercancel`、失焦、工具／workspace／project／connection 世代改變時，
清除計時、pointer capture、進度環、準星與自己的暫存，讓晚到回覆失效。
只有本手勢擁有且仍屬原上下文的暫態可以回復；不將舊專案狀態寫進新專案，
不 abort 別的工作區，也不清掉已存在的整份草稿。controller 的 `cancel()`／`sync()`
供工具與導航退役使用；正式 World、dirty、配號與 history 不因取消增加變更。

例外：空間平面圖的位置已指定、只剩建立表單時（放置已不在指定位置的階段），第二指或 touchcancel 會關掉這張表單，
已填的值不保留。這張表單在手勢之前就在，不屬於上一段「本手勢擁有的暫態」，第 1 節「表單……保有原來的輸入」在這裡也不適用。
理由：沿用起點行為（觸控切片之前，第二指與 pointercancel 就會關這張表單），而且和滑鼠的 Esc、右鍵、切分頁、pointercancel 一致。
零寫入，World 不變（第 8.2 節，`PLAN_FORM_SECOND_FINGER`）。

物件畫布的 ContextMenu／Shift+F10 與滑鼠右鍵、長按共用同一 target／action model。
鍵盤沿 shell 的 ↑↓、Home／End、←→、Enter。Esc 關選單後返回原宿主焦點；
sheet 的回到原點、顯示全部、吸附／格點、定位、清除選取動作關單後，也同步返回宿主。
點擊外部關單保留新目標焦點；導航、開啟物件或表單沿原處理器接續焦點，不一律搶回畫布。
Esc 保留既有層次，先取消自己的表單、再關選單、再由工作區處理；不吞掉下一次工作區 Esc。
文字輸入與 IME composition 的 Enter／Escape／方向鍵仍由輸入法處理，
compositionend 後下一個獨立 Enter 才可執行一項動作。
面內／空間／三視圖的對應鍵盤入口要隨各 adapter 逐一驗證，不假定現已全部具備。

`.r11-press-ring` 為 `aria-hidden="true"` 的暫時圖形，不搶焦點，
不能成為 screen reader 唯一提示。sheet 保留 menu／menuitem 語意及拒絕理由，
不為觸控額外複製一組按鈕或候選確認。使用者可沿既有選單／表單操作，無須能長按才可使用動作。
游標、menu、ring、reticle、pointer 快照、hover、未提交候選不寫入專案；
原本屬 D12 的卡片位置仍循原保存路徑。

## 7. UI 減重與決策界線

本次拿掉／合併：長按入口合流到同一 `#canvasCtxMenu`，按輸入方式在 card／sheet 切換，
不另建觸控命令列；搜尋、子選單、參數表單與理由共用既有模型和 footer。
pan／雙指說明合入原畫布提示，不增加常駐教學區；不把 #352 移除 homeButton 的舊減項重複計入。
每個工作畫面的常駐說明仍遵守 AGENTS 的三塊上限。

**本輪沒有新的需使用者拍板題。** 第一片只縮小實作面，不改既定行為。
跨面／跨專案子圖複製、壓力／橡皮擦、慣性、手勢自訂等未要求能力不插入這次候選。
若將來要變更已決長按時間、準星偏移或移除無障礙替代入口，才另列 A／B 與理由供使用者決定。

## 8. CDP 判準與目前證據界線

新瀏覽器測試必須由 `Input.dispatchTouchEvent` 進實際產品，而非直接呼叫 controller／adapter 代替使用者路徑。

| 判準 | 必須觀察到的結果 |
|---|---|
| 長按入口 | 150ms 環、500ms 同 target sheet；抬起不補 click；相同 contextmenu 不重開 |
| 超過門檻 | 12px 移動不開選單，原單指拖曳仍有對應效果 |
| 雙指 | 正確 ratio／中點／pan，無選取、double tap、建立或 D12 提交副作用 |
| 滑鼠等價 | 同目標、同動作的命令與正式結果相同；未 ready 不接手，busy 時保留原滑鼠允許的檢視選單，單指正式工具不繞過 DOWN／重播時的 busy；原拒絕與候選守門不放寬 |
| 取消／新鮮度 | 第二指、pointercancel、blur、轉場與失效 pin 不能誤提交；重繪保留 DOWN 身分 |
| 可操作性 | 390／1280px、44／64px、disabled 原因、不自動軟鍵盤、鍵盤路徑 |
| 撤回 | 指定撤入口／門檻／第二指取消／typed pin／current 守門，指定產品斷言紅，還原同案綠 |

時序等待必須等可觀察條件、保留原 timeout，不加入 sleep。
只把同案 baseline 0 → 指定產品斷言 1 → 還原 0 當具名撤回證明；
瀏覽器啟動、no CDP、fixture、transport、崩潰或無關失敗不算 kill。
完整 `cdp_test.js` 無 scope／shard 的零失敗序列才可產生 golden，既有段與斷言不得改寫遮掩失敗；
段歸屬、完整 coverage、架構與突變產物依原工具生成。

**2026-11-15 本輪狀態：真 CDP 測試尚未跑到產品斷言，具名 runner 與 0／1／0 待正式可執行環境。**
執行環境的 Chromium 在 AF_UNIX socket 得到 `Operation not permitted`，正式升權嘗試遭自動核准審查拒絕；
未繞過該限制。獨立 native 服務可啟動不代表瀏覽器驗收通過，Browser plugin 亦不提供本測試所需 CDP 入口。
本輪沒有有效先紅／後綠、具名 killed、完整 canvas golden 或段計數生成收據，不以 VM／靜態檢查冒充。
因此原 golden、衍生帳本與架構收據不手寫，整合驗收仍阻擋。

### 8.1 面內觸控切片（2026-12-11，分支 L2）

分支 `claude/r11-face-touch-1797026376`，起點 `87842a9619066504046dad5f89f035a035881f1a`。
**CDP 觸控不等於實機**：以下都是真 Chromium headless 以 `Input.dispatchTouchEvent` 派發的結果，
實體裝置仍列第 9 節。

接法：

- `CanvasTouchGestures.attach` 可註冊多張畫布；DOWN 時由第一個 `eligible` 的 adapter 取得整個手勢，
  第二指一律留給同一 owner。同一 adapter 或同一 surface 重複註冊會丟錯。
- 面內 adapter 的單指重播同一 `fePointerDown`／`fePointerMove`／`fePointerUp`（滑鼠也走這三個），
  只關掉 pointer capture；不另存觸控正式狀態。
- DOWN 當下就寫入的路徑，觸控拖曳時延到抬手才依序重播 DOWN、MOVE、UP，第二指加入時什麼都沒寫：
  角材放置、在草稿第一點按下而閉合外環、共享房間的底圖拖曳（每次變更都是正式的房間歷史）。
  因此共享房間底圖用觸控拖曳時，拖曳中看不到底圖跟著移動，抬手後才一次寫入；一般底圖照舊即時跟手。
  復原筆數也因此不同：觸控一次拖曳是 1 筆房間歷史；滑鼠沿用既有行為，每次 pointermove 都是 1 筆。
  最終位置相同（P1164 `SHARED_TOUCH_SAME_FINAL_AS_MOUSE`）。`公理層.md` 沒有規定拖曳的復原粒度
  （D52 只說改對位使 basisRevision 加一），所以滑鼠這邊不改，另案處理。
- 長按沿原右鍵的 `FaceContextMenu` 開 `#feCtxMenu` 的 sheet；守門與原右鍵相同（busy、拖曳中、非選取工具、未 ready 都不開）。
  sheet 中「推拉」「凹口」這類要表單的項目，先關 sheet 再開原本的 `#feOpPanel`，表單位置不跟 sheet。
- 第二指先由各 owner 還原自己的暫態：頂點／邊／參考線拖曳與 `fe.work`、繪圖草稿（含鏡像）、校準點（整份快照）、框選、
  DOWN 重播改掉的畫面選取（含角材多選與開著的 `fe.op` 表單）、骨架角材選取改掉的檢視器分頁與窄螢幕右欄，
  以及這一指自己畫出的 RoomOutline 框或分隔線（`pointer()` 比對後才 `cancelPointer`）。
- RoomOutline 選取中若滑鼠正按著拉框，觸控重播 DOWN 會換成觸控自己的框；第二指時 `cancelPointer` 帶入手勢前的
  `pointerState()`，滑鼠的框回來，放開滑鼠照常加入它的分隔線（§5「不撤銷他人已確認操作」）。
- 一般底圖拖曳的取消用 `ReferenceWorkspace.restoreView` 回到 DOWN 時的快照：位置、「幾何待核對」旗標、
  未保存狀態都還原，取消本身不新增變更、revision 或歷史。拖曳途中已增加的 revision 不倒退（拖曳本身就是既有的即時寫入）。
  拖曳記下自己最後一次寫入的 revision 與位置；拖曳中若另有寫入（例如透明度滑桿），取消只把位置還原，
  未保存、待核對與已下載狀態保留不動，不蓋掉那次寫入。待核對旗標此時無法分辨是誰設的，保留是安全的一邊。
- 面內縮放範圍 0.02..8；起始 zoom 已低於 0.02 時，縮小不被抬回 0.02。

CDP 段 P1164（28 案，271 項）全過。390 px：長按、單擊選取、sheet 開表單、骨架角材選取後第二指；1400 px：其餘各案。
案例涵蓋角材與閉合外環的觸控與滑鼠命令逐字相同、抬手前零寫入、第二指零寫入；底圖取消後 revision、未保存、待核對、已下載與歷史筆數；
底圖拖曳中另有寫入時取消不蓋掉它；共享房間底圖抬手前零寫入、最終位置與滑鼠相同、1 筆歷史、第二指零歷史；
第二指還原選取、凹口表單、骨架選取的分頁與右欄；RoomOutline 分隔線，以及另一指標（滑鼠）的框在空白鍵平移與重疊兩種情形都保留；
觸控與滑鼠混用；縮放上限 8 與舊 zoom 下界；12 px 即轉成拖曳。
先紅：起點產品長按開成邊拖曳、沒有選單；第一輪審查後先紅在閉合外環抬手前已寫入、底圖取消多一個 revision 並留下待核對、第二指沒還原選取；
第二輪審查後先紅在滑鼠框被觸控覆寫後不回來、拖曳中另有寫入時取消把未保存蓋回已保存、骨架選取後分頁停在屬性。

具名撤回（每項只紅在指定斷言，還原後同案綠）：

| 撤回 | 紅在 |
|---|---|
| 面內 adapter 註冊 | `LONG_PRESS_OPENS_SHEET` |
| 頂點拖曳還原 | `SECOND_FINGER_RESTORES_VERTEX_PREVIEW` |
| 草稿還原 | `SECOND_FINGER_RESTORES_DRAFT` |
| 閉合外環延到抬手 | `DRAFT_CLOSE_NOTHING_BEFORE_LIFT` |
| 底圖位置還原 | `SECOND_FINGER_RESTORES_UNDERLAY` |
| 底圖取消改回 `feChangeUnderlay` | `UNDERLAY_CANCEL_ADDS_NO_REVISION` |
| 校準點還原 | `SECOND_FINGER_RESTORES_CALIBRATION` |
| 角材延到抬手 | `TIMBER_DRAG_NOTHING_BEFORE_LIFT` |
| 選取還原 | `SECOND_FINGER_RESTORES_SELECTION` |
| RoomOutline 取消本指的框 | `SECOND_FINGER_CLEARS_DIVIDER` |
| sheet 表單項先關 sheet | `SHEET_FORM_ITEM_CLOSES_SHEET` |
| 滑鼠 DOWN 退役觸控 | `MOUSE_DOWN_RETIRES_TOUCH_HOLD` |
| 舊 zoom 下界 | `OLD_ZOOM_SHRINK_NOT_LIFTED` |
| 縮放上限 8 | `PINCH_UPPER_BOUND_8` |
| 拖曳門檻 8→20 px | `MOVE_12_PX_STARTS_DRAG` |
| 延後名單漏共享房間 | `SHARED_TOUCH_NOTHING_BEFORE_LIFT` |
| 延後重播漏 MOVE | `SHARED_TOUCH_SAME_FINAL_AS_MOUSE` |
| 選取還原漏 `fe.op` | `OP_SECOND_FINGER_RESTORES_FORM` |
| 選取還原漏 `fe.sel` | `OP_SECOND_FINGER_RESTORES_SELECTION` |
| `restoreView` 漏已下載 | `DOWNLOADED_CANCEL_RESTORES_DOWNLOADED` |
| `cancelPointer` 不比對身分（修正前的產品） | `ROOM_OTHER_POINTER_PAN_MOUSE_BOX_KEPT` |
| `cancelPointer` 不帶回另一指標的框 | `ROOM_OTHER_POINTER_OVERLAP_MOUSE_BOX_KEPT` |
| `restoreView` 不看拖曳中的其他寫入 | `INTERLEAVED_CANCEL_KEEPS_UNSAVED` |
| 拖曳中其他寫入不記成 foreign | `INTERLEAVED_CANCEL_KEEPS_UNSAVED` |
| 不還原檢視器分頁 | `SKELETON_1400_SECOND_FINGER_RESTORES_TAB` |
| 不還原右欄 | `SKELETON_390_SECOND_FINGER_RESTORES_DRAWER` |

前 15 項取自第一輪修正的實作紀錄（第二輪審查抽 4 項重做，結果相同），這一輪沒有重跑；其後 11 項是第二輪審查補的案例與修正，這一輪逐項跑完整 P1164。
「`cancelPointer` 不比對身分」只在修正前的產品紅：現在 `cancelPointer` 帶入手勢前的狀態，框沒換過時還原等於不動，
這個撤回在新產品是等價突變（271/0），身分比對留作防線。P1164 仍是候選段，成本與 golden 待 CI 量測。

### 8.2 空間平面圖與三視圖觸控切片（2026-12-12，分支 L2）

分支 `claude/r11-space-touch-1797032210`，起點 `fbe38be65e4491e861528d52c98ea5f750b8407a`（面內切片分支）；
2026-12-13 合入面內分支第二輪審查後的 head `94f79e1cd3e65fcdf59690a39b3b942ae71e3666`。
**CDP 觸控不等於實機**：以下都是真 Chromium headless 以 `Input.dispatchTouchEvent` 派發的結果，
實體裝置仍列第 9 節。

接法：

- 三個 adapter 都重播原滑鼠的 pointer 處理器，只關掉 pointer capture：平面圖是 `#spacePlanSvg` 的
  `onpointerdown`／`onpointermove`／`onpointerup`（含 `SpaceContextMenu` 的放置草稿），專案三視圖是
  `cvPointerDown`／`cvPointerMove`／`cvPointerUp`（只在檢視工具），空間三視圖是 `bindProjectedGuideDrag` 的處理器。
- 長按沿原右鍵開 #396 的選單：平面圖 `SpaceContextMenu.show(..., presentation:'sheet')`，三視圖
  `ViewContextMenu.openTouch`（同一 `attempt`，原生 `/view/pick` 拾取）。守門沿原右鍵：拖曳中、
  未 ready、專案／空間／修訂已變都不開。平面圖放置草稿還在指定位置時（`SpaceContextMenu.pointing`），
  長按只指定位置、不開選單；位置已指定、只剩建立表單時，平面圖已回到預設工具，長按和右鍵一樣開 sheet
  並取消表單，不補單擊建柱（§3.1）。sheet 版面沿用物件畫布的 CSS（64px 方塊、44px 清單列）。
- busy：這三張畫布的右鍵在 busy 時照樣開選單，寫入項由選單殼的守門停用。長按相同：同一標題、同一組項目、
  同樣的停用，零寫入（§8 滑鼠等價）。實測平面圖的柱是 `size`／`delete` 停用、`reuse` 可用；空白是 `column`／`beam` 停用、
  `reuse`／`view` 可用；兩個三視圖是 `open` 停用，`align`／`hide`／`props` 可用。busy 只擋單指工具
  （單擊建柱、拖曳建樑、三視圖選取與參考線拖曳），adapter 的 `singleEligible` 與重播時的 busy 檢查不變。
- busy 在面內畫布不一樣，原因在右鍵本身：`FaceContextMenu` 的 `begin` 遇 busy 直接不開（`face-context-menu.js`），
  所以面內長按在 busy 時也不開（§8.1 的 `BUSY` 案）；`SpaceContextMenu` 與 `ViewContextMenu` 的 `begin` 沒有這一條，
  busy 交給項目守門。兩邊都是「長按跟自己那張畫布的右鍵」，觸控沒有另訂規則。2026-12-13 在合併後的產品各實測一次：
  面內 busy 右鍵不開、長按不開；平面圖與兩個三視圖 busy 右鍵開、長按開。
- 第二指與 pointercancel：平面圖撤掉本手勢的樑預覽；DOWN 當時已在的放置也取消，不論是還在指定位置的草稿，
  或只剩確認的建立表單（沿 W04 舊行為，零寫入；已填的值不保留，見第 6 節的例外）。三視圖參考線拖曳送 `line history-abort`，面選取回 DOWN 前；
  空間三視圖參考線同樣 abort。
- 過期：參考線拖曳開始後，本手勢自己的 `line history-begin` 不改專案 revision 與原生 revision。拖曳途中任一個變了，
  就是世界被別處改動，這次拖曳中止（`line history-abort`），不送 `drag`（§3.1、§8 取消／新鮮度）。
  中止是整組回滾：落在同一個歷史群組內的別處寫入也一併收回，World 回到拖曳開始前
  （兩個三視圖各一案釘住 `line spec`；第三輪審查另實測 `line canvas-pos` 也被收回）。
  滑鼠在同一情境沒有這項檢查，仍照舊提交（`drag`＋`line history-end`，別處寫入留著）；本片不改滑鼠。
- 平面圖與空間三視圖沒有相機（滑鼠也沒有），`touch-gestures.js` 對沒有 `getCamera` 的 adapter
  在第二指只取消、不平移縮放；剩下的手指放到抬起，不補單指效果。專案三視圖縮放 0.05..20。

更正（2026-12-13，第二輪審查）：

- 本節原先寫「守門沿原右鍵：busy…都不開」，和實測相反：這三張畫布的右鍵在 busy 時是開的。
  當時三個 adapter 多擋了 busy，已拿掉；原案 `PLAN_BUSY_HOLD_OPENS_NO_MENU` 釘的是不等價的那一邊，已改寫。
- 提交 `ecd6f8d2d` 的訊息與註解寫「只剩表單時第二指仍由平面圖原有的第二指監聽取消表單」，不成立：
  第一指在平面圖上時，第二指的 pointerdown 在 `touch-gestures.js` 的 window capture 就被攔下，傳不到那個 document 監聽，
  那一版第二指與 pointercancel 之後表單留著。現在由平面圖 adapter 自己取消，結果回到起點 `fbe38be65` 與 `a72081fc0`。
  adapter 的取消也包含其他讓本手勢中止的事件（手指還按著時的 Esc、視窗縮放、捲動），這一點和 `a72081fc0` 相同；
  這三種只讀程式，沒有案例。
- `spaceTouchCurrent` 原有的 ownDrag 豁免（參考線拖曳開始後不比 revision）已拿掉。它假設自己的 history-begin 會改 revision，
  實際不會：原生 `history-begin` 不動定義 revision，`VIEW_OWN_HISTORY_GROUP_KEEPS_REVISIONS` 釘住這一點；
  修正前的產品跑單擊、參考線拖曳、面拖曳共六案，帶豁免的檢查 43 次，命中 0 次。
  豁免只在世界被別處改動時生效（同一輪量到 6 次），讓過期的拖曳照樣送 `drag` 與 `line history-end`。

CDP 段 P1165（31 案，356 項）全過。390 px：平面圖、專案三視圖、空間三視圖的長按各一案；其餘在 1400 px。
先紅：起點產品長按不開選單（第一版 17 案中 12 案紅）；第一輪審查修正前 `a72081fc0` 紅在 `PLAN_FORM_LONG_PRESS_OPENS_SHEET`，
抬起後退回單擊、多寫一根柱；第二輪審查修正前 `6778b7beb` 紅在 `PLAN_BUSY_COLUMN_LONG_PRESS_OPENS_SHEET`、
`VIEW_BUSY_LONG_PRESS_OPENS_SHEET`、`PROJ_BUSY_LONG_PRESS_OPENS_SHEET`（busy 長按不開）、
`PLAN_FORM_SECOND_FINGER_CLOSES_FORM`（表單留著）、`VIEW_STALE_OWNER_ABORTS_GUIDE_GROUP`（過期拖曳沒有中止）。
第二輪另補五個原產品已綠的缺口案，靠下表的撤回證明會紅：`PLAN_DRAFT_SECOND_FINGER`、`VIEW_NON_VIEW_TOOL`、
`VIEW_PINCH_LOWER_CLAMP`、`PROJ_GUIDE_DRAG`、`PROJ_LONG_PRESS_390`（最後一案沒有專屬撤回）。

第二輪具名撤回（合併後的產品，每項跑完整 P1165，只紅在指定斷言，還原後同案綠）：

| 撤回 | 紅在 |
|---|---|
| 平面圖 `menu:` 加回 `!oc.busy` | `PLAN_BUSY_COLUMN_LONG_PRESS_OPENS_SHEET` |
| `#cv` `menu:` 加回 `!oc.busy`（審查 M09 的反向） | `VIEW_BUSY_LONG_PRESS_OPENS_SHEET` |
| 空間三視圖 `menu:` 加回 `!oc.busy`（審查 M13 的反向） | `PROJ_BUSY_LONG_PRESS_OPENS_SHEET` |
| 取消時只退還在指定位置的草稿，不退表單（修正前的產品） | `PLAN_FORM_SECOND_FINGER_CLOSES_FORM` |
| 取消時不退放置（審查 M04） | `PLAN_DRAFT_SECOND_FINGER_RETIRES_DRAFT_AND_FORM` |
| `#cv` 拿掉 `tool === 'view'`（審查 M06） | `VIEW_NON_VIEW_TOOL_HOLD_SHOWS_NO_RING_OR_MENU` |
| `#cv` 縮放下界 0.05→0.02（審查 M08） | `VIEW_PINCH_LOWER_CLAMP_0_05` |
| 加回 ownDrag 的 revision 豁免（修正前的產品） | `VIEW_STALE_OWNER_ABORTS_GUIDE_GROUP` |
| 空間三視圖抬手不重播 UP | `PROJ_TOUCH_GUIDE_DRAG_SAME_COMMANDS` |

第三輪審查沒有阻擋，列了三個測試缺口；2026-12-14 補三案（只動測試與文件，產品不變，三案在現有產品上都綠）：

- `PROJ_GUIDE_STALE_OWNER`：空間三視圖參考線拖曳途中別處寫入，送 `line history-abort`、不送 `drag` 與 `line history-end`，
  World 與拖曳前相同。和 `VIEW_GUIDE_STALE_OWNER` 共用同一段案例，兩個 adapter 各跑一次。
- `PLAN_BUSY_DOWN_THEN_IDLE`、`PROJ_BUSY_DOWN_THEN_IDLE`：手指按下當時 busy、之後 busy 解除才移動或抬起，
  單擊與拖曳都不啟動工具、不開選單、零寫入（第 1 節「同時檢查 DOWN 當下與重播時的 busy」）。
  觸控在這裡比滑鼠嚴：第三輪審查實測滑鼠同序列會建一根柱。

第三輪具名撤回（每項跑完整 P1165，只紅在指定斷言，還原後 356／0）：

| 撤回 | 紅在 |
|---|---|
| 只在空間三視圖加回 ownDrag 的 revision 豁免（上表那一項紅在 `#cv` 的案例） | `PROJ_STALE_OWNER_ABORTS_GUIDE_GROUP` |
| 平面圖 `singleEligible` 改成恆為 true | `PLAN_BUSY_DOWN_THEN_IDLE_TAP_NO_COMMIT_WORLD`；只留拖曳那一腿時紅在 `PLAN_BUSY_DOWN_THEN_IDLE_DRAG_NO_COMMIT_WORLD` |
| 空間三視圖 `singleEligible` 改成恆為 true | `PROJ_BUSY_DOWN_THEN_IDLE_TAP_NO_COMMIT_ZERO_WRITES`（多送 `line history-begin`／`line history-end`）；只留拖曳那一腿時紅在 `PROJ_BUSY_DOWN_THEN_IDLE_DRAG_NO_COMMIT_WORLD` |

過期防線有四層（移動、抬手、三個 change 事件、body 的 MutationObserver），案例只能證明至少一層有效；
第三輪審查把其中幾層單獨拿掉仍綠，屬重複防線，沒有補案。

第一輪實作紀錄的十二項具名撤回這一輪沒有重跑。空間三視圖 DOWN 的 capture 選項（第二輪審查的 M10）是等價突變：
控制器已經 capture 在同一個元素，沒有案例能分辨。node 測試 `test_r11_space_touch_controller.js` 3 案覆蓋無相機的第二指。
P1165 仍是候選段，成本與 golden 待 CI 量測。

## 9. L5 待使用者實體裝置確認

以下需在對應產品片完成後，以實體裝置與使用者確認取得 L5；CDP 模擬不能代收。

| 裝置／情境 | 實機確認內容 |
|---|---|
| iPhone／iPad Safari | 真長按與 OS callout／文字選取／頁面捲動的競爭；safe-area、橫豎轉向、軟鍵盤升降後 sheet 可達 |
| Android 觸控 | 雙指不同順序落下／抬起、第三指、原生 pointercancel、通知／切 App／失焦後無殘留或誤建立 |
| Pencil／手指／外接設備 | 掌拒、混合輸入、Pencil hover、滑鼠與觸控板仍維持各自原路徑；不宣稱新增筆壓或橡皮擦能力 |
| VoiceOver／TalkBack／輔助操作 | 真觸控探索、朗讀順序、disabled 理由、焦點返回、輔助功能手勢與雙指不衝突；外接鍵盤與 switch access |
| 實體中文 IME | 組字候選確認／取消及 composition 邊界不觸發幾何提交 |
| 精準定位與流暢度 | 56px 準星在手指遮蔽、邊緣、不同 DPR／zoom 下可瞄準；44／64px 實際可點性，真硬體雙指延遲與流暢度 |

## 10. 原稿核對指紋

已取回使用者原 ZIP 並檢視來源與 PNG；私人附件未重新公開，未將原型執行為產品。

| 原件 | bytes | SHA-256 |
|---|---:|---|
| 游標系統右鍵表單設計.zip（28 檔） | 931799 | `665dc63e5fad6886fc2d5fae2c4e7d04fb1e44654ffdb4a33b6b44b6064d9e0f` |
| 規格板 HTML | 41647 | `39613aa7e7ecbc50ce88ecf7e993aee69874cb3551543a97e9fea9da5d1bbec3` |
| `screenshots/02-spec2.png`（手機 sheet） | 22010 | `eae8e7474c6cccd3a1b4da3e1c3112a077abc7ecec011c92c58e56b87b3049da` |
| `screenshots/01-spec.png`（游標構造） | 34502 | `2105ec66f0cbc55f8d870fceb92dbd455700a2d47a78ddfed2298bf150968669` |

原手機圖顯示 sheet、標題與四個動作方塊，但裁切未涵蓋清單底部；原 desktop 圖另核卡片及側表單翻向。
這份紀錄僅為原件回收與像素閱讀，產品仍需同 viewport／狀態的實際比對，不能寫成已通過像素驗收。
