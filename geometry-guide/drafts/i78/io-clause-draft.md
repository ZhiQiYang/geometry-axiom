# #549 輸出入片 09–15 條文草稿（決策包第 13 題）

- 對象：PR #549 head `991c76b2cdeccf0b0f53da7e7d4cf3043ad98311`（`git ls-remote` 今日確認仍是此 head）。
- 條文基準：main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的 `公理層.md`，CRLF 正規化為 LF。PR 沒有改 `公理層.md`（正規化後逐位元相同）。下文行號都指這份檔。
- 本稿是草稿，不是授權。`公理層.md` 沒有動。
- 用途：給使用者逐款核可或否決。決定的單位見第四節：(b)(c)(d) 必須一起決定，其餘各款可以分開決定。
- 第三版（2026-12-05）：依複驗 `verify2-vio2.md` 修 V1、V2 與 N1–N10。逐項見 `fix-io3.md`。
  - 款次改了：前版 (f) 下的 6 個小款拉平成 (f)–(k)，前版 (g) 改為 (l)。對照：前版 (f)(1)→(f)、(f)(2)→(g)、(f)(3)→(h)、(f)(4)→(i)、(f)(5)→(j)、(f)(6)→(k)、(g)→(l)。
  - 否決單元與補丁檔名不變（A、B、E、F1–F6、G），對應款次見第四節。
- 第四版（2026-12-05）：依第三版驗證的兩項意見修 (a)、(k)。逐項見 `fix-io3.md` 末節。
  - (a)：取得暫存長度與配置讀回緩衝失敗，不再要求特定診斷碼（避免與 I33:1608 對同一件事要求不同的碼）。
  - (k)：限定為從回報視窗送出的回報。自動回報與快速標記列入「刻意不寫」。
- 第五版（2026-12-05）：依第四版驗證 `verify2-vio4.md` 修 B1、N-a、N-b、N1、N3、N5–N8。逐項見 `fix-io5.md`。
  - (a)：對橋接與建模執行器都不規定診斷碼或狀態，只規定請求失敗、不回傳文字或快照、錯誤非空、建模執行器非零結束、橋接不改 World。(a) 不再要求任何診斷碼值；碼的歸屬依 I33 等既有條文（第三節）。（第七版更正：這裡原寫「全稿不再要求任何診斷碼值」，但當時 (l) 仍寫狀態與兩個診斷碼；第七版才拿掉，見下。）
  - (b)：涵蓋命令列 SVG 未給 `--out` 時的預設路徑。
  - (l)：寫入執行緒未結束也算未能確認；終止至多送一次；拿掉「目前唯一…的平台」括號，改列條件。
  - 物理理由不再用「唯一途徑」。
  - 新增第八節「核可後的落地步驟」。候選 T1 拿掉診斷碼與狀態斷言；T3 加 2 項。
- 第六版（2026-12-05）：依第五版驗證的兩項意見修改。逐項見 `fix-io5.md` 末節「第六版」。
  - (c)：末句寫明輸出路徑本身是符號連結時 (b)(c) 都不適用。第五版「(b) 的目的地照字面指輸出路徑本身」那句解讀會讓 (c) 禁止程式現行行為，已拿掉。
  - 第八節：補上登錄執行器公理版本對與採納鏈、決策佇列核可紀錄兩步，以及它們對突變證據的影響。
- 第七版（2026-12-05）：依第五版兩份驗證（`verify-io5-clause.md`、`verify-io5-code.md`）其餘意見與彙整者的決定修改。逐項見 `fix-io7.md`。
  - (l)：拿掉狀態詞與兩個診斷碼，只規定行為：期限內未能確認，不論逾時或正常結束，都判本次驗證失敗，不回報通過；無法觀察群組同樣判失敗。條文全文不再有任何診斷碼或狀態詞。候選 T3 的 `I78L_*_NOT_PASS` 斷言改為只驗「沒有通過」。
  - 第三節：採納註記的先例照實寫（R09b 沒有加）；加不加併入條文核可。
  - 第七節：`clause` 欄改指哪條，依 I33 檢討的結果決定；拿掉沒有對應的「照第三節的分法」。
  - 第八節：插入前逐條 diff 給使用者核可；部分核可時重排款次，重排後的全文併在同一次核可。
  - 「刻意不寫」：Windows 補送終止的條件照程式寫；新增場景匯入預備的關檔。
  - 第一至七節談 (a)(l) 的程式碼值時不再寫字面，改述為「寫檔類、容量類、記憶體類」或「清理失敗那個碼、逾時那個碼」；逐字碼值只留在測試識別字與 log 裡。第八節步驟 5 引用的版本不符錯誤與 `AXIOM_*` 常數名與 I78 無關，照寫。
  - 驗證後修訂（`verify-io7-code.md`）：第五節片 15 共用期限那列原說「這項紅證明的是共用期限與碼的優先順序」，不對。既有測試修前紅在碼值斷言；拿掉非條文斷言後，期限斷言修前照綠，條文「各步共用，不重新起算」沒有修前紅。已改寫該列，並補候選 T3 `I78L_SHARED_DEADLINE`（修前紅）。逐項見 `fix-io7.md` 末節。
- 第八版（2026-12-05）：依第七版兩份驗證（`verify-io7-clause.md`、`verify-io7-code.md`）的非阻擋意見修改。逐項見 `fix-io8.md`。
  - (l)：末句改為「本款不規定失敗的狀態與診斷碼」，拿掉「兩者依既有條文」。既有條文沒有專門規定驗證清理失敗或逾時的狀態與碼。(a) 的同一句不動，理由見 `fix-io8.md`。
  - 第八節步驟 1：部分核可時，物理理由同步刪改。
  - 第七節：「超過 1 MiB 留 `I33`」附 I33 原文行號；關檔也列為可能屬 I33。
  - 第四節：「斷言名都掛 `I78` 款次」加 `T3_TIMEOUT_PATH_CONTROL` 例外。
  - 候選 T3：路徑對照拆成獨立測試，不再排在 `I78L_SINGLE_TERMINATE` 之前；補丁 SHA 更新。
  - `test_scenario_cleanup_contract.py` 的引用範圍改到 `finally` 尾段（`:148-197`）。

## 一、逐片實際行為與現有依據

判定用語：
- **有**：可從現有條文推出，不必新增。
- **部分**：結果方向可推出，但形狀或範圍推不出。
- **無**：找不到可推出的條文。

查過但不適用的條文（以下各片不再重複）：
- I63c:1963「保存未完成須明示」：同行寫明「本款只規定本附件」，不能外推。
- I36:1631「介面明示保存狀態」：限工程草稿與發布目錄。I36:1633「匯入失敗保留當前 World 與專案」：限匯入。
- R50:2702「拒絕、不產生檔案」：限裁切方案匯出的新鮮度核對，不談寫檔失敗。
- I70(e):2053「不寫出重開時會被拒絕的場景或專案」：限身分帳不完整。
- R4（boundary-pair 段）:2161「保存結果須明示尚未保存」：限 boundary-pair 未完成輸入。
- 分層契約 H:77 只指派責任層（檔案、序列化、模型交換屬宿主），沒有給出寫檔或輸出失敗時的行為。
- `公理層.md` 全檔沒有「下載」「原檔」「暫存檔」「寫入失敗」這些詞（`grep` 查過）。

### 09 dump（`26d42c05b`）

行為：
- `geometry-web/web_bridge.c:1036` `emit_dump_text`：先把 dump 寫進暫存，再整份讀回。
- 暫存建立失敗：`:1050` 回 `ok:false`、錯誤「暫存檔失敗，未存檔」，另帶 `code` 欄。修前回 `ok:false` 但沒有 `code`。
- 寫出或讀回失敗：`:1083` 回 `ok:false`、錯誤「場景文字寫出失敗，未存檔」，另帶 `code` 欄，不帶 `text`。修前回 `ok:true`，`text` 可能是空字串或截斷（Y7 seed 7002 case 11）。
  - 「讀回」包括取得暫存長度（`web_bridge.c:1063` 移到結尾與 `ftell`）、倒回開頭（`:1064` `fseek(SEEK_SET)`）、配置讀回緩衝（`:1065-1066` `malloc`）與讀取本身（`:1067-1068`）。任一步失敗，`text` 留在 NULL，走 `:1082-1083` 的同一則拒絕。
  - 實測（候選測試的測具，`fixio/io3/logs/print_codes.txt`）：`ftell`、`rewind`、`malloc`、`read` 四種注入，dump 與去身分 dump 都回同一則拒絕（`ok` 為 false、錯誤「場景文字寫出失敗，未存檔」、同一個 `code` 值）。
  - 程式不分辨失敗原因，四種回同一個 `code`。哪些失敗屬 I33:1608 的容量不足，第四版驗證指出判準未寫（第三節）。(a) 不規定任何一步的碼。
  - main 的 `emit_dump_text` 用 `fgets` 逐段串流，沒有 `malloc`（`git show 16f64b652:geometry-web/web_bridge.c` 的 `:1056-1072`）。配置緩衝這一步是本片新增的。
- 兩種失敗都不改 World。
- 兩則拒絕的 `code` 值是實作細節，條文不規定（見第三節「與 I33 的重疊」）。現由 #549 自己的測試 `DUMP_IO_REFUSAL_CODE_IS_IO`（`test_dump_io_contract.py:109`）與 `H6_DUMP_CLOSE_IO_CODE` 釘住。

依據：**部分**。
- R4:2139–2140「dump = World → DSL 序列化：幾何 + 放置 + canvas-pos 全部輸出，重放逐字相同」。回 `ok:true` 卻給空或截斷文字違反 R4，所以「拒絕」推得出。
- 推不出的是拒絕的形狀：不帶 `text`、非空錯誤。`code` 值條文不規定。

### 10 原生寫檔（`820a3b891`）

行為：
- `geometry-app/native/atomic_output.inc`（新檔）：
  - `:67` `atomic_output_begin`：在目的地同資料夾建 `<目的地>.tmp-<pid>-<序號>`，用 `wbx` 獨占建立。
  - `:86` `atomic_output_finish`：寫出、`fflush`、`fclose` 都成功，才 `:96` 用 `rename`（Windows `MoveFileExW`）一次取代目的地。
  - 任一步失敗：目的地不動，並嘗試刪掉本次暫存檔（`:65` 呼叫 `:43-50` 的 `atomic_output_remove`）。`remove`／`_wremove` 不查回傳值；刪除失敗時暫存檔會留下，也不回報。
  - `:22`、`:71`、`:95`：目的地已存在但不是一般檔（資料夾、裝置）就拒絕。
  - `:1-3` 註解：這是原子取代邊界，不宣稱斷電持久性。
- `current_geometry.c:2640`：命令列 SVG 三視圖改走這條路徑（`:2641` 呼叫 `atomic_output_begin`）。輸出路徑有兩種，都經 `:10861` 進同一個函式：
  - 給了 `--out`（`:10589` 解析）：`:10848` 起照抄使用者指定的路徑。
  - 沒給：`:10855-10856` 用 `path_beside_source` 組出原始碼旁的 `current_geometry.svg`。修前直接 `fopen(path,"wb")` 截斷原檔；失敗時還會 `remove(path)`，等於刪掉使用者原檔。
- `current_geometry.c:10897` `emit_scene_file` 與 `:4741`：桌面視窗「匯出場景檔」改走同一路徑。輸出路徑由存檔對話框選定（`:4735` `GetSaveFileNameW`，預填 `canvas_export.scene`）。失敗時狀態列寫「✗ 匯出失敗，原檔未變更；請檢查空間與寫入權限後重試」。修前不查 `fclose`，寫失敗也顯示「✓ 已匯出 .scene」。
- `geometry-web/web_bridge.c:1078`：dump 暫存 `fclose` 失敗也走 `:1083` 的同一則拒絕。
- `geometry-web/web_bridge.c:1188` `flush_response`、`:1219`、`:1225`、`:1418`：回覆寫不出去時，stderr 寫「橋接回覆寫出失敗，已停止處理後續指令。」，以 exit 1 結束，不處理下一行指令。修前不查 `fflush(stdout)`。

依據：**無**。
- 匯出場景檔使用去身分 dump，這點有 I72:2071，但那是修前就有的行為，與失敗處理無關。
- 「寫檔失敗時原檔不變」「非一般檔拒絕」「失敗訊息」「橋接回覆寫不出就停」都找不到條文。

### 11 瀏覽器寫入（`9407edaf6`）

行為：
- 場景匯出 `geometry-web/app.js:1818-1829`：
  - 原生回覆 `ok:false`（`:1822`）或缺 `text`（`:1823`）時，不建立下載，狀態列顯示「✗ 匯出失敗：…」（`:1827`）。
  - 建立 Blob、URL、元素或 `click` 任一步拋錯，同樣顯示「✗ 匯出失敗：…」。修前這些錯誤沒被接住。
  - 成功文字由「✓ 已匯出 canvas_export.scene」改為「已產生 canvas_export.scene 下載；請確認下載完成。」（`:1826`）。
- 專案保存 `geometry-web/reference-workspace.js`：
  - `:1916`：`save()` 接住 `saveProjectFile()` 的任何拋錯，都在狀態列加寫「✗ 專案未保存：<原因>」，原因是錯誤訊息，沒有訊息時用「保存失敗」。範圍不只寫入失敗，也包括寫入前的拒絕：
    - `:1921` 忙碌中（「操作進行中，請稍候。」）；
    - `:1928` 視窗草稿未套用、`:1929` `assertSaveReady`；
    - `:1937` 檔案選擇器出錯（`AbortError` 除外）、`:1938` `assertContext`、`:1939` `exportSnapshot`；
    - 寫入、下載各步失敗。
  - `:1937`：使用者在檔案選擇器按取消（`AbortError`）時 `return`，不拋錯，所以不顯示「專案未保存」。
  - 探針 `fixio/probe_save.cjs`（用 head 的 `tests/fixtures/reference_workspace_vm.cjs`）：head 上選擇器出錯、忙碌、草稿未套用三種都出現「✗ 專案未保存：…」，取消不出現；換成 `9407edaf6^` 的 `reference-workspace.js`，四種都不出現。四種情形 `saved` 都是 false、`lastSavedAt` 都是 null。輸出在 `fixio/logs/probe_save.txt`。本版已轉成候選測試，見第六節 T4。
  - 修前修後都有的另一條提示：「保存專案」按鈕（`:2315`）與專案動作選單的保存（`:2321`）都包在 `:170` 的 `safe` 裡，拋錯時以 toast 顯示錯誤訊息。`:1916` 的狀態列文字是另外加的。
  - `:1940`：寫入失敗時呼叫 `writable.abort()`；`abort` 本身失敗時，仍拋出原失敗。修前也呼叫 `abort`，差別只在 `abort` 同步拋錯時會蓋掉原失敗。
  - `:1903-1906`：下載保存（無檔案寫入介面時，`:1949`）建立下載失敗時，照樣釋放 URL。錯誤往上拋、專案不標已下載，這兩點修前就是如此；這段的差異只有釋放 URL。
- 本機恢復資料 `reference-workspace.js:230-237`：交易內的操作拋錯就 `transaction.abort()`，先前紀錄保留。修前操作拋錯時，已排入的寫入可能照樣提交。
- 其他下載匯出：失敗不再被吞掉，也不漏釋放 URL。
  - 顯示失敗訊息的：料單 CSV `app.js:7819`（「料單匯出失敗：」）、參數包 `parameters.js:994`（「參數包匯出失敗：」）、做法包 `engineering-workspace.js:931`（「做法包匯出失敗：」）、筆記 `document-cases.js:513`（「無法匯出筆記：」）、空間模型 `space-workspace.js:1052`（「模型匯出失敗：」）。
  - 把錯誤交給上層的：裁切 CSV `cutting-workspace.js:49`、來源快照 CSV `source-inspector-app.js:12`、斷面模型 `section-profile-workspace.js:101`。

依據：**無**。
- 「下載只是交給瀏覽器、不是寫入確認」在程式裡已是慣例：專案下載保存（main 就有，`reference-workspace.js:1949`）、筆記、做法包都這樣寫。但條文沒有。
- 專案保存失敗要明示：只有 I63c:1963（限補資料附件）、I36:1631（限工程草稿）、R4:2161（限 boundary-pair）三處局部規定，沒有專案層的一般規定。草稿 (f) 就是補這條一般規定，範圍照 `:1916` 的實際行為，涵蓋所有未完成的保存，不只寫入失敗。
- 釋放下載網址（`:1903-1906` 與 (i) 各檔的 `finally`）只是資源回收，使用者看不到差異，比照片 13，不寫條文。

### 12 建模輸出（`253449b16`）

行為（`geometry-core/model_base.c`，標準場景暫存）：
- 下文把建模執行器的三個診斷碼值簡稱為寫檔類、容量類、記憶體類（逐字碼值見 `fixio/io3/logs/print_codes.txt`；都是實作細節）。
- `:516-517`：暫存 `fclose` 失敗，回 `UNSUPPORTED` 與寫檔類碼，不輸出 `base_scene` 或 `legacySnapshot`。這是本片新增的。
- 其餘各步修前就會拒絕，但診斷碼不一：
  - `:496-497` 建立失敗、`:500-501` 寫出失敗、`:515` 讀取失敗：`UNSUPPORTED` 與寫檔類碼，clause 欄 `I32`。
  - `:503-505` 讀回前的 `ftell` 失敗或倒帶 `fseek(SEEK_SET)` 失敗：與「超過 1 MiB」共用同一個條件，回 `UNSUPPORTED` 與容量類碼，clause 欄 `I33`。
  - `:507-508` 讀回緩衝 `malloc` 失敗：`UNSUPPORTED` 與記憶體類碼，clause 欄 `I33`。
  - 每一條都經 `:30` 的 `model_error`：輸出 `ok:false` 與非空 `message`，回傳 1，所以以非零狀態結束。
  - 實測（`fixio/io3/logs/print_codes.txt`）：create、write、read → 寫檔類；ftell、rewind → 容量類；malloc → 記憶體類；六種都是 exit 1、`status` 為 `UNSUPPORTED`、輸出不含 `base_scene`。
- `:540-543`：`stdout` 清空失敗時，stderr 寫「模型資料寫出失敗，未完成輸出。」，以 exit 1 結束。修前只查 `ferror`，沒有 `fflush`，exit 可能是 0。

依據：
- `stdout` 部分：**有**。I31:1583–1584「整個請求失敗，不輸出冒充完整的成功包」。回覆沒送完整卻以 0 結束，就是冒充成功。
- 暫存各步：**部分**。讀回已完成後才關檔失敗，內容不一定不完整，所以 I31 推不出一定要拒絕。這和 09／10 的 dump 關檔是同一問題，併入草稿第 (a) 款。
- 狀態與診斷碼不寫進條文：同一類失敗現在回三種碼。(a) 對建模執行器只要求失敗、非空錯誤、非零結束、不輸出基底，這四點每一步都做到。狀態現在都是 `UNSUPPORTED`，條文也不規定（第三節「與 I33 的重疊」）。

### 13 宿主暫存（`1ffa7d6da`）

行為：
- 6 個 transport（`boundary_pair_transport.py:104`、`definition_import_transport.py:50`、`engineering_transport.py:52`、`framing_template_transport.py:87`、`timber_edit_transport.py:98`、`workspace_view_transport.py:107`）把 `path = Path(stream.name)` 移到 `write` 之前。
- 效果：寫入一半失敗時，`finally` 也會刪掉這個暫存檔。`source_inspector_transport.py:21` 本來就是這個順序。
- 修前修後都不會把未寫完的檔交給橋接：`with` 區塊結束前不呼叫 `ask_bridge`。

依據：**不需要**。
- 唯一差別是系統暫存資料夾裡會不會殘留檔案；`test_host_write_contract` 驗的就是這點。
- 輸入、輸出、接受／拒絕、可見文字都沒變，使用者看不到差異。這是資源清理，不寫條文。

### 14 回報暫存（`19cdef11e`）

行為：
- `geometry-web/feedback.js:235-242` `queue()` 改回傳是否真的寫進 `localStorage`。
- 回報視窗的送出（`:353` `send`，由 `:303` 的「送出」鈕觸發）：
  - `:366-368`：送出失敗後，只有暫存成功才寫「已暫存在瀏覽器」；否則寫「寫入失敗，且未能暫存在瀏覽器；請保留此視窗並稍後重試：…」。收集回報內容失敗時 `payload` 是 undefined，同樣走「未能暫存」。
  - 失敗分支不呼叫 `closePanel`（`:349-352` 才會清空內容），所以已填寫的內容與視窗都保留。
  - 修前不論暫存成敗都寫「已暫存」。
- 另外兩條入口本片沒改，也做不到「明示未能暫存」：
  - 自動回報 `:256` `autoReport`（呼叫點 `:103` 橋接器或伺服器異常、`:140` JS 例外、`:146` 未處理的 Promise 拒絕）：送出失敗時 `:270-271` 只在收集成功後呼叫 `queue`，不看回傳值，也不顯示任何東西。收集失敗時連暫存都不試。
  - 快速標記 `:371` `quickMark`（`:417` Shift+F8）：失敗時 `:378` 只 toast「快速標記失敗:…」，不暫存，也不提暫存。
  - 兩者都不說「已暫存」（`grep -n '暫存' feedback.js` 只命中 `:367-368`）。

依據：**無**。
- `公理層.md` 只有 I72:2071 提到「寫入回報」要用去身分 dump，沒有談暫存失敗。

### 15 隔離驗證的清理（`991c76b2c`）

行為（`geometry-web/scenario_verify.py`）：
- `:205`、`:221`：讀 `/proc` 判斷程序身分，只看本次自建的 session／group。
- `:294`：清理期限從開始清理時起算 5 秒，各步共用，不重新起算。修前各步各自計時（逾時後等帶頭者 5 秒，再對三個執行緒各等 1 秒）：候選 T3 在修前檔上實測 `109.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE`（假時鐘自 100 起算，`fixio/io7b/logs/red-T3v7b-pre.txt`）。
- `:243-246`：送訊號前，若啟動時已記下帶頭者身分（`owner`），先核對帶頭者的啟動時間；不符（PID 被重用）就不送訊號。
- `:369`：Linux 上，送出 SIGKILL 後輪詢到本群組沒有存活成員為止。
- `:377-378`：期限內沒清完、無法觀察本群組、帶頭者沒結束，或讀取、寫入執行緒（`readers`、`writer`）任一沒結束，都以失敗結束：`:378` 的 `_fail` 拋出 `ModelError`（`:63-64`），`_run_bounded` 不回傳輸出；狀態 UNSUPPORTED，碼值是實作細節，下文稱「清理失敗那個碼」。寫入執行緒負責把請求送進子程序的標準輸入。修前只看讀取執行緒。這個檢查在 `:381-382` 的逾時判斷之前，所以逾時又清不完時，回的是清理失敗那個碼，不是逾時那個碼；兩者都是失敗。
- `:297-305` `stop()`：以 `stop_sent` 保證一次呼叫 `_run_bounded` 至多送出一次終止；之後再呼叫 `stop()` 直接返回。修前逾時時送兩次（逾時分支一次、`finally` 一次）：候選 T3 在修前檔上實測 `1 != 2 : I78L_SINGLE_TERMINATE`（`fixio/io5/logs/red-T3-Gpre.txt`）。
- 平台範圍：
  - `owner` 只在 Linux 建立（`:274`）。只有 Linux 等整個群組清空，也只有 Linux 做帶頭者身分核對。
  - 其他 POSIX 平台：`:341` 的 `process.wait` 已回收帶頭者，`:345-349` 的 `finally` 照樣呼叫 `stop()`，`:248` 對同一個編號 `killpg`，沒有身分核對。若編號已被別的群組帶頭者重用，會送到別人的群組。探針 `vio2/probes/probe_g.py`（把 `sys.platform` 設成 `darwin`）本次重跑：`killpg calls [(15378, <Signals.SIGKILL: 9>)] leader reaped before killpg: True`（`fixio/io3/logs/probe_g_rerun.txt`）。
  - Linux 上若啟動時讀不到身分（`:279-285` 失敗，`owner` 留在 None），也會不經核對就 `killpg`，但結果一定是失敗（`:284-285` 設 `cleanup_failed`，`:377-378` 拋錯）。探針 `fixio/io3/probe_owner_none.py`：拋出 `ModelError`，碼是清理失敗那個碼；`killpg calls [(15353, <Signals.SIGKILL: 9>)]`。
  - Windows：`:251` 只在帶頭者還沒結束（`process.poll() is None`）時才 `taskkill /T`。Windows 行為沒有實跑，未查證。
- 未自建群組的呼叫（`:625-627` `owns_process_group=False`）不掃描、不對群組送訊號。這是修前就有的行為。

依據：**部分**。
- I72:2073 承認「方案的隔離驗證」這個程序存在。
- I33:1608–1609 規定資源不足時用 UNSUPPORTED，不誤報成 INVALID。
- 推不出的是：回報前要確認自己的程序與讀寫執行緒已結束、清不完就判失敗（不論逾時或正常結束），以及終止只送一次。清理失敗與逾時同時發生時回哪個碼，是實作細節，不寫進條文（「刻意不寫」）。

## 二、要新增的範圍

- 新增：09 的拒絕形狀；10 全部；11 中有可見差異的部分（專案保存未完成的提示含寫入前拒絕、寫入中止、場景匯出、其他下載不吞錯、恢復資料交易）；12 的暫存各步拒絕；14；15 的清理確認。
- 不新增：
  - 12 的 `stdout`：I31 已涵蓋。
  - 13、11 的下載網址釋放、10 的暫存檔刪除是否成功：都是資源清理，使用者看不到差異。13 的差異測得到（`test_host_write_contract`），但不改輸入、輸出、接受／拒絕或可見文字。

## 三、條文全文草稿

### 放在哪裡、為什麼

- 新條 **I78**，接在 I77（`公理層.md:2116-2122`）之後、`## 三、推演規則`（`:2124`）之前。
- 為什麼放在第二節（不變量）：這些都是「失敗時拒絕、不冒充成功」的守門，不是推導規則。
- 為什麼用新條、不附加到既有條：
  - 可以掛的 I36、I63c、I72 都限定在特定資料。I63c:1963 還明寫「本款只規定本附件」。
  - 附加上去會讓人誤以為只適用該資料，所以另立一條。
- 編號：
  - I77 是目前最後一條 I。
  - main 與 81 張開著的 PR head 的 `公理層.md` 都沒有 I78（逐張 `git show <head>:公理層.md | grep` 查過）。
- 格式照 I75–I77（`:2097-2122`）：
  - 條頭一行「I78 <名稱>：」，不加括號註記。純文字 I 條頭沒有「（宿主契約 H）」的先例；它只出現在粗體段落式條頭（`:992`、`:1002`、`:1939`、`:1949`、`:2807`、`:2819`）。分層歸屬依分層契約 H:77，不另標。
  - 各款縮排 4 格，以 (a)(b)… 編號，一款一行。
  - 不用巢狀小款。`公理層.md` 的 8 格縮排只用於續行（例：`:1998`）；數字小款只出現在不分字母款的條文，而且也是 4 格（R45 `:2654-2660`、R47 `:2673-2681`、R57 `:2789-2793`、R61 `:2867-2872`）。所以前版 (f) 下的 6 個小款拉平成 (f)–(k)。
  - 最後一行「物理理由：」，同 I75 `:2105`、I76 `:2114`、I77 `:2122`。這行是理由，不是可測的行為；第五節不為它列測試。

### 條文全文（核可後原樣插入 `公理層.md:2122` 之後，前後各空一行）

```
I78 寫出失敗不冒充完成：
    (a) 原生橋接的 dump 與去身分 dump，以及建模執行器讀取的標準場景，都先整份寫入暫存再讀回使用。讀回包括取得暫存長度、配置讀回緩衝、倒回開頭與讀取。暫存的建立、寫出、讀回或關閉任一步失敗，該次請求即失敗：不回傳任何場景文字或基底快照，回覆帶非空錯誤。橋接失敗時不改 World；建模執行器失敗時以非零狀態結束。本款不規定失敗的狀態與診斷碼，兩者依既有條文。
    (b) 命令列 SVG 三視圖與桌面視窗「匯出場景檔」寫到使用者指定或預設的輸出路徑時，先在同一資料夾寫完整暫存檔，寫出、清空緩衝與關閉都成功後，才一次取代目的地。建立、寫出、清空緩衝、關閉或取代任一步失敗即回報失敗：目的地維持失敗前的狀態，原有檔案仍在且逐位元不變。失敗時只嘗試移除本次建立、尚未取代目的地的暫存檔，不動其他檔案；移除本身失敗不另行回報。成功時目的地是本次的完整內容，資料夾內不多出其他檔案。
    (c) 目的地已存在但不是一般檔案（例如資料夾或裝置）時，拒絕輸出，不寫入、不取代、也不刪除它。輸出路徑本身是符號連結時，(b) 與本款都不適用：是否拒絕、取代連結本身還是寫到其目標，條文不規定。
    (d) 桌面視窗匯出場景檔失敗時，狀態列明示匯出失敗且原檔未變更。
    (e) 原生橋接無法寫出某一則回覆時，在錯誤輸出說明，以非零狀態結束，不再處理後續指令。
    (f) 瀏覽器端保存專案因任何錯誤而未完成時，包括保存前的檢查拒絕（例如操作進行中）、取得檔案位置失敗、產生專案內容失敗，以及寫入或下載任一步失敗：專案不因這次保存標為已保存或已下載，不記錄保存或下載時間，狀態列顯示「專案未保存」及原因。使用者在選擇檔案位置時取消，不算失敗，不顯示「專案未保存」。保存是否進行仍依各資料的個別規則；本款只規定未完成時的標記與提示。
    (g) 以檔案寫入介面保存專案時，已建立寫入後，寫入或完成寫入失敗，即中止這次寫入；中止本身失敗時，仍回報原來的失敗。
    (h) 瀏覽器端匯出場景文字時，原生回覆失敗或缺少場景文字，不建立下載；建立下載任一步失敗，同樣不視為已匯出。兩種情形都在狀態列顯示匯出失敗。下載交給瀏覽器後，提示只說已產生下載並請使用者確認下載完成，不稱已匯出或已保存。
    (i) 料單 CSV、裁切 CSV、參數包、做法包、來源快照 CSV、筆記、空間模型與斷面模型的下載匯出，建立下載失敗時不得吞掉錯誤：由該入口顯示失敗訊息，或把原錯誤交給呼叫它的操作。
    (j) 寫入本機恢復資料時，交易中的操作失敗即中止整筆交易，先前的恢復紀錄保持不變。
    (k) 從回報視窗送出的回報送出失敗、改存瀏覽器暫存時，只有暫存確實寫入，才可以說已暫存。讀取或寫入暫存失敗，或回報內容收集失敗時，在回報視窗明示未能暫存；先前的暫存內容不變，已填寫的內容保留，回報視窗不關閉。
    (l) 方案的隔離驗證（I72）回報任何結果前，須在清理期限內確認本次直接啟動的程序已結束，且送入其標準輸入、讀取其標準輸出與錯誤輸出的工作也都已結束。清理期限自開始清理起算 5 秒，各步共用，不重新起算。期限內未能確認，不論本次是逾時還是正常結束，都判本次驗證失敗，不回報驗證通過。在 Linux 上、且本次驗證自建程序群組時，另有四點：確認範圍擴及該程序群組，含留在群組內的衍生程序；無法觀察該程序群組，同樣判失敗，不回報驗證通過；啟動時已記下帶頭者身分者，送出終止前先核對，身分不符就不送；終止至多送出一次，不重送。其他平台，或未自建程序群組時，本款不規定終止送給哪些程序、送幾次，也不規定衍生程序。本款不規定失敗的狀態與診斷碼。
    物理理由：方案經由寫出的檔案、程式間的回覆與瀏覽器內的暫存離開程式；寫到一半或根本沒寫出的結果若被當成完成，使用者會以為方案已存好，直到下次開檔才發現少了東西。驗證若在自己啟動的程序結束前就回報，報的不是最終結果。
```

### 與 I33 的重疊（核可 (a) 前請一併看）

- I33:1608–1609：「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED，診斷碼 CAPACITY / PRECISION；不將能力不足誤報為幾何 INVALID」。
- (a) 涉及的失敗，有些可能屬於這種情形。第四版驗證（`verify2-vio4.md` B1）指出，不只取得長度與配置緩衝：
  - 取得暫存長度：`ftell` 在位置超出 `long` 時以 EOVERFLOW 失敗（POSIX 定義）。`long` 是 32 位元的平台（Windows）上，2 GiB 以上的 dump 會不會走到這條，未查證。
  - 配置讀回緩衝：`malloc` 失敗是記憶體不足。
  - 建立與寫出：#549 自己的測試注入的建立失敗是 `RLIMIT_NOFILE`（EMFILE），寫出失敗是 `RLIMIT_FSIZE=0`（`test_dump_io_contract.py:10-14`），都是行程資源上限；`web_bridge.c:1058-1059` 註解也寫「磁碟滿、檔案大小上限」。
  - 「已知合法輸入超出執行器資源」是否包括執行時環境耗盡（記憶體、磁碟空間、檔案大小上限、檔案代號上限），I33 沒寫判準。
- 本稿的處理：(a) 對橋接與建模執行器都不規定診斷碼，也不規定狀態（UNSUPPORTED、INVALID 等）。只規定五點：請求失敗、不回傳場景文字或基底快照、錯誤非空、建模執行器非零結束、橋接不改 World。
  - 碼與狀態的歸屬仍依 I33 等既有條文。I78 不新增碼，也不改變任何既有條文對碼的要求。
  - 這樣 I78 與 I33 不會對同一件失敗要求不同的碼，也不必先替 I33 寫判準。
  - `公理層.md` 全檔目前沒有第三、四版 (a) 要求的那個診斷碼（main LF 版 `grep -cw` 為 0，見 `verify2-vio4.md` N-c）。本版條文與採納註記都不寫它，不在公理層引入新詞彙。
- 程式現況（實作細節，條文不背書也不禁止）：
  - 橋接各步回同一個 `code` 值（`web_bridge.c:1050`、`:1083`；實測 `print_codes.txt`），由 #549 的 `DUMP_IO_REFUSAL_CODE_IS_IO`、`H6_DUMP_CLOSE_IO_CODE` 釘住。這兩項比條文嚴，但不衝突。
  - 建模執行器：建立、寫出、讀取、關檔回寫檔類碼，`ftell`／倒帶回容量類碼，`malloc` 回記憶體類碼（`model_base.c:497`、`:505`、`:508`），狀態都是 UNSUPPORTED。
  - 這些值與 I33 是否相符，是 I33 的適用問題，與 I78 核不核可無關。列在第七節，不是條文要求。
- 前兩版的寫法與問題：
  - 第三版要求橋接全部讀回失敗帶特定碼，`malloc`、`ftell` 會同時落在 I78 與 I33 的 CAPACITY。
  - 第四版把這兩步移出，但建立與寫出仍要求特定碼，而它們同樣可能是資源耗盡（B1）。
  - 本版整個拿掉碼與狀態的要求。

### 檔頭採納註記（核可後再加，日期與原話照核可當天填寫）

先例不一致：`公理層.md:6-63` 有 13 則採納註記，從 GEO-128 到最後一則 GEO-262（I74）；R09b 新增 I75–I77 時沒有加（main 第一個 `I75` 命中在 `:2097`，檔頭沒有對應的註記）。所以這則註記不是「照先例」。

本稿仍建議加，理由：註記寫明「不宣稱斷電後的持久性」與「未進 main 前不得宣稱支援」，兩句都直接限定 I78 的範圍。加不加是條文全文核可的一部分，由使用者核可時一併決定；不加，第八節步驟 1 就跳過這則。要加時，放在檔頭註記區最後一則（`:61-63`）之後：

```
> **寫出失敗守門已採納（2026-12-__，#549 輸出入片 09–15）**：依使用者「<核可原話>」，新增 I78。
> 只規範所列輸出入口在寫出失敗時的拒絕、原檔保留與提示；不宣稱斷電後的持久性。條文採納不等於功能已完成，未進 main 前不得宣稱支援。
```

### 刻意不寫進條文的內容

這些是程式現況，但沒有測試或不屬條文層級：
- 暫存檔命名、`wbx` 獨占建立、128 次重試。
- (a) 各步失敗的狀態與診斷碼（橋接與建模執行器都算），以及建模執行器的 clause 欄：程式現況見上節「與 I33 的重疊」；歸屬依 I33 等既有條文。
- (l) 失敗的狀態與診斷碼，以及清理失敗與逾時同時發生時回哪一個碼：
  - 程式現況：清理失敗那個碼優先（`scenario_verify.py:377-382`），狀態都是 UNSUPPORTED。#549 的 `H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（`tests/test_scenario_cleanup_contract.py:148-197`）斷言這個碼值，比條文嚴，屬實作細節。
  - 第六版以前的 (l) 寫明狀態、兩個碼與優先順序。第七版拿掉，理由同 (a)：`公理層.md` 全檔沒有這兩個碼（main LF 版 `grep -c` 為 0），條文不在公理層引入新詞彙；兩者都是失敗，拿掉優先順序不影響「不回報通過」。
  - 第八版再拿掉 (l) 末句的「兩者依既有條文」：既有條文沒有專門規定驗證清理失敗或逾時的狀態與碼。I33:1607-1609 只管容量與精度不足；程式 `_fail` 依狀態填 clause 欄（UNSUPPORTED 填 `I32`，`scenario_verify.py:63-64`），那是實作，不是條文規定。所以 (l) 照實寫「本款不規定」。
- 輸出路徑本身是符號連結時的行為（(b)(c) 都不適用，見 (c) 末句）：
  - Linux 實測（探針 `fixio/io5/probe_symlink.c`，log `fixio/io5/logs/probe_symlink.txt`）：
    - 連結指向一般檔：`atomic_output.inc:30` 的 `stat` 跟著連結看到一般檔，放行；成功後 `:59` 的 `rename` 取代的是連結本身。連結變成一般檔、內容是新的；原目標檔不變。
    - 連結懸空（目標不存在）：`stat` 回 ENOENT，放行；成功後連結同樣變成一般檔。
    - 連結指向資料夾：拒絕，連結不動。
    - 連結與目標在不同資料夾：暫存檔建在連結所在的資料夾（`:79` 以目的地路徑加字尾命名），目標所在資料夾不多檔。
  - Windows（`_wstat64`、`MoveFileExW`）未查證。
  - 第五版這裡寫「條文不背書也不禁止」，又說「(b) 的『目的地』照字面指輸出路徑本身」。這兩句互相矛盾：照字面，(c) 的「已存在但不是一般檔案」也指路徑本身，而符號連結本身不是一般檔案，懸空連結也算已存在；(c) 就會要求拒絕，程式卻跟著連結判斷、放行，再取代連結本身。核可後 #549 的現行行為會變成推不出的 bug。第六版拿掉那句解讀，改在 (c) 末句明寫：輸出路徑本身是符號連結時，(b)(c) 都不適用。
  - 為什麼不改寫成「(c) 跟著連結判斷」：那等於背書 Linux 的 `stat` 行為，而且成功時仍要決定「目的地」指連結還是目標；Windows 的 `_wstat64` 對連結怎麼判斷未查證。「取代連結」還是「寫穿到目標」是產品取捨，要規定得先決定，入 `決策佇列.md`。
  - 不適用 (b) 的代價：連結情形失敗時「原檔逐位元不變」也沒有條文保證。Linux 上程式在 `rename` 前不碰連結與目標；實測四例中唯一失敗的一例（連結指向資料夾）連結不動。條文不寫。(d) 的狀態列提示照常適用。
  - 候選測試與 #549 的 (b)(c) 測試都沒有用符號連結當目的地（候選目錄 `grep -rn 'symlink\|islink'` 0 行；head 的 `test_atomic_output_contract.py`、`atomic_output_harness.c` 同樣 0 行），這一改不動任何測試。
- 場景匯入預備的讀回關檔：`geometry-web/scene-import-bridge.inc:25` `cmd_load_prepare` 用與 dump 相同的暫存讀回（`:30-38`），但 `:39` 的 `fclose(file);` 不查回傳值，也就是片 10 修 dump 之前的寫法。#549 沒動這個檔（`git diff 16f64b652...991c76b2c` 0 行）。
  - (a) 的字面範圍只有 dump、去身分 dump 與建模執行器的標準場景，不含匯入預備，所以不違反 (a)。
  - 不開程式工單：匯入預備關檔失敗就拒絕，現有條文推不出；照改會引入推不出的行為。要納入，得先擴 (a) 的文字並經使用者核可，再改程式。
- 自動回報與快速標記的暫存提示：(k) 只管回報視窗。
  - 自動回報（`feedback.js:256-273`，呼叫點 `:103`、`:140`、`:146`）送出失敗時，收集成功才嘗試暫存，不看暫存成敗，也不顯示任何東西。
  - 快速標記（`:371-380`）失敗只 toast「快速標記失敗:…」，不暫存。
  - 兩者都不說「已暫存」，所以不違反 (k) 的第一句；但做不到「明示未能暫存」。要納入得先改程式。
- 非 Linux 平台與未自建程序群組時的終止：
  - 程式在其他 POSIX 平台會對已回收的帶頭者編號送 `killpg`（`scenario_verify.py:341`、`:345-349`、`:248`），條文不背書，也不禁止。要禁止得先改程式。
  - 這些情形程式同樣至多呼叫一次終止（`:297-305` 的 `stop_sent` 不分平台）。但 Windows 的一次終止可能送出兩個動作：先以 `subprocess.run` 呼叫 `taskkill /T /F`（`:253-255`）；只有這個呼叫本身拋 `OSError` 或逾時（`subprocess.TimeoutExpired`）時，才另以 `process.kill()` 補送（`:256-257`）。`taskkill` 回非零結束碼不會補送（`:255` `check=False`）。Windows 沒有實跑。所以「至多一次」只寫進 Linux 的四點。
- 錯誤文字的逐字內容，例如「未存檔」「請檢查空間與寫入權限後重試」：條文只要求「明示失敗」。例外有兩處：(d) 要求明示「原檔未變更」，(f) 要求出現「專案未保存」字樣。
- 暫存檔刪除是否成功：程式不查（`atomic_output.inc:43-50`、`:65`），(b) 只寫「嘗試移除」。
- 斷電持久性：程式自己註明不宣稱（`atomic_output.inc:1-3`）。條文也不寫。
- 下載網址的釋放（`H6_*_URL_RELEASED`、`H6_EXPORT_OWNED_URL_RELEASED`）：有測試，但只是資源回收，使用者看不到差異，比照片 13 不寫。

## 四、不核可時的撤回範圍

### 決定單位

- 撤回以「否決單元」為單位。共 10 個，單元名就是補丁檔名：

| 單元 | 款 | 單元 | 款 |
|---|---|---|---|
| A | (a) | F3 | (h) |
| B | (b)(c)(d) | F4 | (i) |
| E | (e) | F5 | (j) |
| F1 | (f) | F6 | (k) |
| F2 | (g) | G | (l) |

- (b)(c)(d) 只能一起決定：三款是同一個原子輸出機制（`atomic_output.inc`）。只否決 (c) 或 (d)，要另寫新程式（拒絕非一般檔的分支、改寫 GDI 失敗訊息），不是撤回。
- 撤回後，該單元管的行為回到 main `16f64b65`；同檔內片 01–08 的改動不動。唯一例外是 A：09 的拒絕本體保留，錯誤文字「場景文字寫出失敗」是新的可見文字，依據 R4:2139–2140（見下表）。
- 候選測試跟著單元走：T1 屬 A，T2 屬 B，T3 屬 G，T4 的 `I78F_*` 屬 F1、`I78H_*` 屬 F3。否決哪個單元，對應的候選就不交；斷言名都掛 `I78` 款次（唯一例外是 T3 的路徑對照 `T3_TIMEOUT_PATH_CONTROL`：它不是 (l) 的要求，不掛 I78），款不入條文就會指向不存在的條款。
  - 否決 A 時整份 T1 不交。09 的拒絕本體仍由 R4 要求：建立、寫出失敗由既有 `test_dump_io_contract`、`test_y7_io_failures` 守住；讀回四步（取得長度、配置緩衝、倒回、讀取）在否決 A 後沒有具名測試，要不要另以 R4 命名補測，見第七節。
- 每個單元有一份撤回補丁，從 head `991c76b2c` 起算，格式 `git diff -U0`：
  - 位置：`/tmp/claude-0/-home-user-geometry-axiom/0956dffb-6196-51b6-92f4-1795c1c4dacb/scratchpad/fixio/units/<單元>.patch`。
  - 套用：依 A、B、E、F1、F2、F3、F4、F5、F6、G 的順序，逐份 `git apply --unidiff-zero`。
  - 補丁只刪該單元自己的測試和產品 hunk。共用的測具、輔助函式、suite 檔留著，因為別的單元還要用。
  - 已套用 `fix549.patch`（內容同 `fix549-core.patch`）時，B 之後再套 `units/B-fix549.patch`，見 B 列。
- 共用檔只在「用到它的單元全被否決」時整檔刪除：

| 同時否決 | 另外整檔刪除 | 為什麼不能早刪 |
|---|---|---|
| A、B、E | `tests/test_atomic_output_contract.py`、`tests/dump_close_harness.c`、`tests/suites.d/py__test_atomic_output_contract.json` | `dump_close_harness.c` 同時供 A 的關檔注入（`:9-15`）與 E 的 stdout 注入（`:16-17`）使用；setUpClass（`test_atomic_output_contract.py:22-23`）缺檔會讓整個類別編譯失敗 |
| F1、F2、F3 | `geometry-web/canvas_sections/P5356.js`、`geometry-web/cdp_sections.d/P5356.json`；若已套用 `fix549.patch`／`fix549b.patch`，另刪 `product-architecture.d/exclusions/geometry-web/canvas_sections/P5356.js.json` | P5356 的專案段供 F1、F2，場景段供 F3 |
| F1–F6 | `tests/test_write_safety.js`、`tests/suites.d/node__write-safety.json` | 六個單元共用 `downloadEnv`、`between`、`turn` 等輔助函式 |

- 前一版寫「撤 `820a3b891`＋`679249fc4` 整組」「撤 `9407edaf6`＋`9f774b477` 整組」，是錯的：
  - 撤 `820a3b891` 整組會連帶拿掉 A 的橋接關檔檢查（`web_bridge.c:1078`）；撤 `679249fc4` 整組會拿掉 A、E 的測試。
  - 撤 `9f774b477` 會在 `tests/test_write_safety.js` 撞上 `108f26f34`（F6 的測試），發生 modify/delete 衝突。
  - 撤 A 時刪 `dump_close_harness.c` 會讓 E 的測試編譯失敗；也漏了 `test_model_output_contract.py` 的關檔測試。
  - 本版改用逐單元補丁，以上四點都已避開，驗證見下。

### 各單元的撤回內容與撤回後行為

| 單元 | 撤回內容（補丁 `units/<單元>.patch`） | 撤回後的行為 |
|---|---|---|
| A (a) | `web_bridge.c`：`:1078` 改回 `fclose(tmp);`；兩則拒絕拿掉 `code` 欄，文字改為「暫存檔失敗」（與 main 逐字相同）、「場景文字寫出失敗」；刪 `:1049` 的拒絕契約註解。`model_base.c:516-518` 改回 `fclose(dump);`，`stdout` 部分（`:540-543`）保留。測試：刪 `test_dump_io_contract.py:109` 的 `DUMP_IO_REFUSAL_CODE_IS_IO` 斷言與 `:6` 文件字串中的 `code` 欄敘述；刪 `test_atomic_output_contract.py:89-103` `test_dump_close_failure_*`；刪 `test_model_output_contract.py:36-46` `test_canonical_close_failure_refuses_success`。`dump_close_harness.c`、`model_output_harness.c` 保留（E 與 `stdout` 測試還要用）。 | 09 的拒絕保留，依 R4:2139–2140：寫出或讀回失敗回 `{"ok":false,"error":"場景文字寫出失敗"}`；暫存建立失敗回 `{"ok":false,"error":"暫存檔失敗"}`，與 main 逐字相同。兩者都不帶 `code`、不帶 `text`。這是照 main 既有的暫存失敗格式（`26d42c05b` 的刪除行）；產品 JS 沒有任何地方讀這個 `code`（對碼值字串 `git grep` 只命中其他 `eng_bridge_error` 與測試）。暫存關檔失敗時，dump 照常回 `ok:true` 和完整文字（探針實測：`{'ok': True, 'text': '<52 chars>'}`）；建模執行器關檔失敗照常輸出基底。建模執行器其餘各步（建立、寫出、定位、配置、讀取）修前就拒絕，撤 A 不動它們。 |
| B (b)(c)(d) | 還原 `820a3b891` 的 `current_geometry.c` 三段，刪 `geometry-app/native/atomic_output.inc`。測試：刪 `tests/atomic_output_harness.c`；刪 `test_atomic_output_contract.py:20-21`（setUpClass 編 atomic 測具）與 `:25-87`（`output`、`failed_stage` 與 9 個 atomic／GDI 測試）。`web_bridge.c` 不動。若已套用 `fix549.patch`，再套 `units/B-fix549.patch`：刪 `product-architecture.d/sources/geometry-app/native/atomic_output.inc.json`，並拿掉 `product-architecture.json` 的 `unistd.h` 條目（`fix549.patch:291-305` 新增，purpose 寫明給 `atomic_output.inc` 用；head 上 `#include <unistd.h>` 只有 `atomic_output.inc:14` 一處）。 | SVG 直接截斷寫入，失敗時刪掉不完整的一般檔（原檔也會沒了）。GDI 匯出不查關檔，寫失敗仍可能顯示「✓ 已匯出 .scene」，只有開檔失敗才顯示「✗ 無法寫入檔案」。目的地是資料夾或裝置時照舊嘗試寫入。撤回後 `current_geometry.c` 與 `820a3b891^` 逐位元相同。套過 `B-fix549.patch` 後，`product-architecture.json` 與 head 逐位元相同（blob `2637789f2`）。 |
| E (e) | `web_bridge.c`：刪 `flush_response`，三處 `if (!flush_response()) return 1;` 改回 `fflush(stdout);`。`:1078` 不動。測試：刪 `test_atomic_output_contract.py:105-113` `test_bridge_output_failure_stops_before_next_command`。 | 橋接回覆寫不出去時，不寫錯誤輸出，繼續處理後續指令，最後以 0 結束。 |
| F1 (f) | `reference-workspace.js:1916` 改回只記 `noteSaveOutcome`、不寫狀態；`:1903-1906` `download()` 改回原寫法。測試：刪 `test_write_safety.js:23` 的 `H6_PROJECT_FAILURE_VISIBLE` 斷言、`:48-55` `H6_PROJECT_DOWNLOAD_*`；刪 `P5356.js:37` 的 `PROJECT_FAILURE_VISIBLE`。 | 保存未完成時（寫入前拒絕、寫入或下載失敗），狀態列不寫「專案未保存」；失敗仍拋給呼叫者並記入 `saveOutcome`。不是完全無聲：從「保存專案」按鈕（`reference-workspace.js:2315`）或專案動作選單（`:2321`）觸發時，`:170` 的 `safe` 仍以 toast 顯示錯誤原因（main 就是這樣）；其他呼叫者（例如 `engineering-adapter.js:185` 的 `saveProject`）是否顯示，由呼叫者決定，未查證。下載保存建立下載失敗時，不釋放已建立的網址。 |
| F2 (g) | `reference-workspace.js:1940` 改回 `await writable.abort().catch(()=>{})`。測試：刪 `test_write_safety.js:20` 的 `H6_PROJECT_OWNED_WRITER_ABORTED` 斷言、`:25-30` `H6_PROJECT_ABORT_FAILURE_PRESERVES_PRIMARY_ERROR`；刪 `P5356.js:39` 的 `PROJECT_OWNED_ABORT`。 | 寫入失敗仍會呼叫 `abort`（main 就有）；但 `abort` 同步拋錯時，回報的是 `abort` 的錯誤，不是原來的失敗。 |
| F3 (h) | 還原 `9407edaf6` 的 `app.js` 第一段（`:1818-1829` 場景匯出）。測試：刪 `test_write_safety.js:57-78`（`sceneExporter` 與 7 個 `H6_SCENE_*`）；刪 `P5356.js:41-51` 場景段。 | 場景匯出成功顯示「✓ 已匯出 canvas_export.scene」。建立下載拋錯時沒有接住、沒有失敗訊息。原生回覆缺 `text` 時照樣建立下載。原生回覆 `ok:false` 時顯示「✗ <錯誤>」。 |
| F4 (i) | 還原 `9407edaf6` 的 `app.js` 第二、三段（料單 CSV）與 `cutting-workspace.js`、`document-cases.js`、`engineering-workspace.js`、`parameters.js`、`section-profile-workspace.js`、`source-inspector-app.js`、`space-workspace.js`。測試：刪 `test_write_safety.js:105-129`（`exportsUnderTest` 與 16 項）。 | 空間模型、筆記建立下載失敗時沒有訊息；其他匯出的錯誤訊息沒有「…匯出失敗：」前綴；失敗時部分入口不釋放網址。 |
| F5 (j) | 還原 `reference-workspace.js:230-237`。測試：刪 `test_write_safety.js:80-103`（`recoveryWriter` 與 3 項）。 | 恢復資料交易中的操作拋錯時不中止交易，已排入的寫入可能照樣提交。 |
| F6 (k) | 還原 `19cdef11e` 的 `feedback.js`。測試：刪 `test_write_safety.js:131-148`（`H6_FEEDBACK_QUEUE_*` 4 項，即 `108f26f34` 加的部分）。 | 從回報視窗送出失敗時，不論暫存成敗都顯示「已暫存在瀏覽器」。自動回報與快速標記不受影響（本片沒改它們）。 |
| G (l) | 還原 `991c76b2c` 的 `scenario_verify.py`；刪 `tests/test_scenario_cleanup_contract.py`、`tests/suites.d/py__test_scenario_cleanup_contract.json`（`49e85bba0` 新增，只有 G 用）。 | 正常結束時送一次 SIGKILL 給自建群組；逾時時送兩次（逾時分支一次、`finally` 一次，T3 實測 `1 != 2`）。只等帶頭者，不等衍生程序結束。寫入執行緒沒結束不影響結果。逾時一律回逾時那個碼（清不完也一樣；兩者都是失敗）。各清理步驟各自計時。沒有帶頭者身分核對。 |
| 不受影響 | 09 的拒絕本體、12 的 `stdout`、13：有條文或使用者看不到差異，否決任何單元都不撤。 | — |

### 撤回的驗證

- 環境：scratchpad 的 sparse worktree，detach 在 `991c76b2c`；native 在 `unshare -Urm` 私有 namespace 建置（`bridge`、`core`）。腳本 `fixio/run_units.sh`，log 在 `fixio/logs/`。
- 套用：10 個單元的全部 1023 個非空子集，依固定順序套到暫存 index（`fixio/subsets.sh`），log 在 `fixio/logs/subsets.txt`。
- 測試（每列都是從 head 重新套用）：

| 撤回的單元 | 結果 |
|---|---|
| A | `test_dump_io_contract` 4 OK；`test_y7_io_failures` 2 OK；`test_atomic_output_contract` 10 OK；`test_model_output_contract` 2 OK |
| A＋B | 上述四檔 4／2／1／2 全 OK；探針實測回覆：關檔失敗 `{'ok': True, 'text': '<52 chars>'}`（dump、去身分 dump 各一）；暫存建立失敗 `{'ok': False, 'error': '暫存檔失敗'}`；寫出失敗 `{'ok': False, 'error': '場景文字寫出失敗'}` |
| A＋E | `test_atomic_output_contract` 9 OK |
| B | `test_atomic_output_contract` 2 OK |
| E | `test_atomic_output_contract` 10 OK |
| B＋E | `test_atomic_output_contract` 1 OK |
| A＋B＋E＋整檔刪除 | `test_dump_io_contract` 4、`test_y7_io_failures` 2、`test_model_output_contract` 2 全 OK |
| F1／F2／F3／F4／F5／F6 | `test_write_safety.js` 各 35／38／32／23／36／35 項全過 |
| F1＋F2 | 34 項全過 |
| F1＋F2＋F3＋刪 P5356 | 27 項全過 |
| F1–F6＋整檔刪除 | 測試檔已刪；產品檔比對見下 |
| G | `test_scenario_verify` 37 OK；`test_host_write_contract` 4 OK |
| 全部 10 單元＋三組整檔刪除 | 27 檔，84+／1074−；`git grep` 找不到 `dump_close_harness`、`atomic_output_harness`、`atomic_output.inc`、`test_atomic_output_contract`、`test_write_safety`、`write-safety`、`P5356`、`test_scenario_cleanup_contract` 的殘留引用 |
| `fix549.patch`＋B＋`B-fix549.patch`（第三版新增） | 三份依序套用成功；`product-architecture.json` 的 blob 回到 head 的 `2637789f2`；`git grep 'atomic_output\|unistd'` 在 `geometry-core/domain-decoupling`（排除 evidence）沒有命中 |

- 子集套用：1023 個子集全部套用成功，`ok=1023 bad=0`。
- 複驗另跑了 3 個新組合（C1：A＋E＋F6＋G；C2：B＋F3＋F5；C3：B＋E＋F1＋F2＋F4＋G），7 個 py suite 與 52 個載入被撤產品檔的 node suite，pass／fail 數與 head 逐列相同（`verify2-vio2.md` 第 (4) 項）。

- 全部 10 單元一起撤回後的產品檔：
  - `cutting-workspace.js`、`document-cases.js`、`engineering-workspace.js`、`parameters.js`、`section-profile-workspace.js`、`source-inspector-app.js`、`feedback.js` 與 main 逐位元相同。
  - `app.js`、`reference-workspace.js`、`space-workspace.js`、`current_geometry.c` 與 `820a3b891^` 逐位元相同（剩下的差異屬片 01–08）。
  - `scenario_verify.py` 與 `991c76b2c^` 逐位元相同。
  - `model_base.c` 與 main 只差 `stdout` 那段（片 12 保留部分）。
  - `web_bridge.c` 與 main 只差 09 的讀回本體，兩則拒絕不帶 `code`。
- P5356 從未在 Chromium 執行（被成本收據擋住），F1–F3 對它的刪改只確認了 `node --check` 語法、以及疊在 `fix549b.patch` 之上也能套用（7 種組合都套得上）。刪改後 P5356 的 canvas 量測要重做：需要維護方。

撤回後要做的連帶工作（維護方）：
- 移除或修改的測試與 suite 都是 #549 自己新增的檔，不在 main，不影響 main 的證據。A、B、E 會改 `tests/` 頂層的 `.py`（`test_dump_io_contract.py`、`test_atomic_output_contract.py`、`test_model_output_contract.py`），連同 #549 的突變收據一起重產。
- #549 本身的 149 筆突變收據原本就已過期（見審查 7431557270），撤回後仍要整批重產。
- 撤回後的架構與 canvas 登錄能不能全綠：未查證。原 CLI 一次只報第一個錯，head 與撤回後都先停在同一個既有錯誤（`R386_NATIVE_EXACT_EXPECTED: node:h6_cold_open`、`R386_CANVAS_COST_RECEIPT_REQUIRED: P4313`）。

## 五、逐款對照表

- 「現有測試」只算 #549 head 上已存在、且在 Linux 實跑過的測試。P5356（Chromium）從未執行，不算在內，另列在備註。
- 「撤回紅」：在 worktree 只撤 P10／P11／P14／P15 的產品 commit、保留 head 測試，再跑一次，失敗的斷言。原始輸出摘錄在 `impl-io.md`。
- 「候選測試」：第六節的 T1–T4，放在 scratchpad，未提交。紅綠都已實跑。

| 片 | 草稿句 | 現有測試（檔案:具名斷言） | 撤回紅 | 候選測試 |
|---|---|---|---|---|
| 09 | (a) 橋接 dump：建立、寫出失敗 → 不帶文字、非空錯誤、World 不變 | `tests/test_dump_io_contract.py`：`DUMP_IO_DEIDENTIFIED_FAILURE_REJECTED`、`DUMP_IO_PLAIN_FAILURE_REJECTED`、`DUMP_IO_TMPFILE_*_REJECTED`、`DUMP_IO_REFUSAL_HAS_NO_TEXT`、`DUMP_IO_FAILURE_ZERO_WRITE`。另有 `DUMP_IO_REFUSAL_CODE_IS_IO`（斷言 `code` 值），比條文嚴，屬實作細節；`tests/test_y7_io_failures.py`：`Y7_DUMP_IO_FAILURE_REJECTED` | 本次沒撤 09（R4 已要求拒絕），撤回後仍綠。修前紅見 #549 留言 7436943005：1／1／4、1／1／2 | — |
| 09 | (a) 橋接讀回四步（取得長度、配置緩衝、倒回開頭、讀取）失敗 → 拒絕、不帶文字、非空錯誤、World 不變（不驗碼） | 無 | — | T1 `I78A_BRIDGE_{FAIL_CLOSED,NO_TEXT,VISIBLE_ERROR,WORLD_UNCHANGED}`（ftell、rewind、malloc、read） |
| 10 | (a) 橋接 dump 關檔失敗 | `tests/test_atomic_output_contract.py`：`H6_DUMP_CLOSE_FAIL_CLOSED`、`_NO_TEXT`、`_VISIBLE_ERROR`、`_WORLD_UNCHANGED`。另有 `H6_DUMP_CLOSE_IO_CODE`（斷言 `code` 值），比條文嚴，屬實作細節 | 紅：`H6_DUMP_CLOSE_FAIL_CLOSED` | — |
| 12 | (a) 建模執行器關檔失敗 → 失敗、非零、非空錯誤、無快照 | `tests/test_model_output_contract.py`：`H6_MODEL_CANONICAL_CLOSE_EXIT`、`_NOT_SUCCESS`、`_MESSAGE`、`_NO_SCENE`、`_NO_SNAPSHOT`。另有 `H6_MODEL_CANONICAL_CLOSE_IO`（斷言寫檔類碼），比條文嚴，屬實作細節 | 本次沒撤 12。修前紅見 7436943005：1／1／3 | — |
| 12 | (a) 建模執行器建立、寫出、定位、配置、讀取失敗 | 無（修前行為，其他地方有沒有測試未查證） | — | T1 `I78A_MODEL_*`（create、write、ftell、rewind、malloc、read；一般與 `--neutral-sources` 各一） |
| 12 | `stdout` 清空失敗 → exit 1（不需新句，I31:1583–1584） | `H6_MODEL_STDOUT_FLUSH_EXIT`、`_MESSAGE` | 同上 | — |
| 10 | (b) 五個失敗階段，原檔逐位元不變；本次暫存已移除 | `test_atomic_output_contract.py`：`H6_{CREATE,WRITE,FLUSH,CLOSE,REPLACE}_FAIL_CLOSED`、`_ORIGINAL_EXISTS`、`_ORIGINAL_BYTES`、`_NO_OWNED_TEMP_LEAK`（svg、scene 各一）。`_NO_OWNED_TEMP_LEAK` 驗的是移除成功時的情形；移除失敗不回報，條文也只寫「嘗試移除」 | 紅：svg 的 WRITE／CLOSE 原檔被刪（`H6_WRITE_ORIGINAL_EXISTS`、`H6_CLOSE_ORIGINAL_EXISTS`）；FLUSH／REPLACE 回成功 `(1,0)`；scene 各階段 `ASSERT:H6_SCENE_CHECKED_COMMIT_BOUNDARY` | — |
| 10 | (b) 成功時完整取代、無多餘檔；只清本次暫存 | `H6_CREATE_SUCCESS`、`H6_REPLACE_SUCCESS`、`H6_REPLACE_EXACT_BYTES`、`H6_RENAME_RETIRES_OWNERSHIP`、`H6_RENAME_KEEP_OTHER_OWNER` | 紅：scene 成功路徑、`(1,1) != (1,0)` | — |
| 10 | (c) 資料夾、裝置拒絕且不動 | `H6_DIRECTORY_REFUSAL`、`H6_DEVICE_REFUSAL`。**注意**：`H6_DEVICE_REFUSAL`（`test_atomic_output_contract.py:67-71`）拿系統 `/dev/full` 當目的地。非 root 時突變也會因權限失敗，分辨不出；root 下若 (c) 被突變停掉，`rename` 會把 `/dev/full` 換成一般檔，有破壞性 | 撤回後仍綠。修前 SVG 對資料夾、`/dev/full` 也會失敗，只是路徑不同；scene 路徑無修前對照 | T2 `I78C_FIFO_*`：在測試自己的暫存資料夾建 FIFO 當目的地，不碰系統裝置。建議交回 #549，取代 `:67-71` 的 `/dev/full` 段 |
| 10 | (d) GDI 失敗訊息含「原檔未變更」 | `H6_GDI_FAILED_SAVE_MESSAGE`、`H6_GDI_CHECKED_COMMIT_BOUNDARY`、`H6_GDI_NO_DIRECT_TRUNCATE` | 紅：`H6_GDI_CHECKED_COMMIT_BOUNDARY`。**弱點**：這三項是對 C 原始碼文字比對，Linux 上沒有 GDI 行為測試 | — |
| 10 | (e) 橋接回覆寫不出 → 錯誤輸出、exit 1、不處理下一行 | `H6_STDOUT_ERROR_EXIT`、`H6_STDOUT_ERROR_DIAGNOSTIC`、`H6_STDOUT_STOP_BEFORE_NEXT_COMMAND` | 紅：`H6_STDOUT_ERROR_EXIT`（3 個子測） | — |
| 11 | (f) 寫入或下載失敗 → 不標已保存／已下載、不記時間、狀態列「專案未保存」 | `tests/test_write_safety.js`：`H6_PROJECT_{CREATE,WRITE,CLOSE}_FAIL_CLOSED`（`saved`、`downloaded`、`lastSavedAt` 斷言與 `H6_PROJECT_FAILURE_VISIBLE`）、`H6_PROJECT_DOWNLOAD_{BLOB,URL,ELEMENT,CLICK}`（含 `lastDownloadAt` 與 `H6_PROJECT_DOWNLOAD_FAILURE_VISIBLE`） | 紅：7 項全紅。CREATE／WRITE／CLOSE 與 DOWNLOAD_BLOB／URL 停在 `H6_PROJECT_FAILURE_VISIBLE`、`H6_PROJECT_DOWNLOAD_FAILURE_VISIBLE`；DOWNLOAD_ELEMENT／CLICK 先停在 `H6_PROJECT_DOWNLOAD_URL_RELEASED`（網址釋放，不屬條文），排在提示斷言之前，所以這兩項沒有單獨證明提示的修前紅 | — （P5356 另有 `PROJECT_FAILURE_VISIBLE`、`PROJECT_FAILURE_ZERO_WRITE`，未執行） |
| 11 | (f) 寫入前拒絕（忙碌、選擇器出錯、草稿未套用）→ 狀態列「專案未保存」及原因、不標已保存 | 無 | — | T4 `I78F_PROJECT_REFUSED_BEFORE_WRITE_{PICKER,BUSY,SHELL_DRAFT}` |
| 11 | (f) 使用者取消選擇檔案位置 → 不顯示「專案未保存」 | 無 | — | T4 `I78F_PROJECT_PICKER_CANCEL_IS_NOT_FAILURE`（排除句，修前修後相同；紅用突變證明） |
| 11 | (g) 已建立寫入後失敗 → 中止寫入；中止失敗仍回報原失敗 | `H6_PROJECT_{WRITE,CLOSE}_FAIL_CLOSED` 的 `H6_PROJECT_OWNED_WRITER_ABORTED`（CREATE 要求 0 次）、`H6_PROJECT_ABORT_FAILURE_PRESERVES_PRIMARY_ERROR` | 紅：`H6_PROJECT_PRIMARY_ERROR`。`OWNED_WRITER_ABORTED` 修前就成立（main 已呼叫 `abort`），該 3 項修前的紅來自 `H6_PROJECT_FAILURE_VISIBLE` | — （P5356 `PROJECT_OWNED_ABORT`，未執行） |
| 11 | (h) 拒絕／缺文字不建下載；建立失敗顯示失敗；成功只說已產生下載並請確認 | `H6_SCENE_DOWNLOAD_{BLOB,URL,ELEMENT,CLICK}`、`H6_SCENE_DOWNLOAD_IS_NOT_DISK_ACK`（查「下載」「確認」）、`H6_SCENE_NATIVE_IO_REFUSAL_NEVER_CREATES_BLOB`、`H6_SCENE_MISSING_TEXT_REFUSED` | 紅：7 項全紅（`H6_SCENE_DOWNLOAD_REPORTS_FAILURE`、`H6_SCENE_DOWNLOAD_NOT_SAVED` 等） | — |
| 11 | (h) 提示不稱已匯出或已保存 | **無**。Node 版只查「下載」「確認」；只有 P5356 `DOWNLOAD_IS_NOT_DISK_ACK` 查這句，但 P5356 從未執行，不算 | — | T4 `I78H_SCENE_DOWNLOAD_NEVER_CLAIMS_EXPORTED` |
| 11 | (i) 其他 8 種下載失敗不吞錯 | `H6_{TIMBER_CSV,CUTTING_CSV,PARAMETER,ENGINEERING,SOURCE_CSV,NOTES,SPACE_MODEL,SECTION_MODEL}_{ELEMENT,CLICK}_FAILURE` | 紅：15／16（`SOURCE_CSV_CLICK` 修前就綠） | — |
| 11 | (j) 恢復資料操作失敗 → 整筆中止、舊紀錄不變 | `H6_RECOVERY_OPERATION_FAILURE_ABORTS_TRANSACTION`；`H6_RECOVERY_COMMIT_FAILURE_PRESERVES_PREVIOUS_RECORD`（修前就綠） | 紅：`H6_RECOVERY_OPERATION_FAILURE_ABORTS_TRANSACTION` | — |
| 13 | （不需新句） | `tests/test_host_write_contract.py`：`H6_HOST_OWNED_PARTIAL_FILE_REMOVED` 等 | 本次沒撤。修前紅見 7436943005：1／3／4 | — |
| 14 | (k) 回報視窗：只有真寫入才說已暫存；失敗明示未能暫存、舊暫存不變、內容保留 | `H6_FEEDBACK_QUEUE_{GET,SET,COLLECT}`：`H6_FEEDBACK_NO_FALSE_STORAGE_ACK`、`_STORAGE_FAILURE_VISIBLE`、`_PREVIOUS_QUEUE_BYTES`；`H6_FEEDBACK_QUEUE_SUCCESS`：`_STORAGE_ACK_AFTER_SET` | 紅：GET／SET／COLLECT 3 項（`H6_FEEDBACK_NO_FALSE_STORAGE_ACK`）；SUCCESS 修前就綠 | — |
| 15 | (l) Linux：確認自建群組清空、不碰其他 session | `tests/test_scenario_cleanup_contract.py`：`H6_SCENARIO_OWNED_GROUP_DRAINED`、`_TERMINAL_GROUP_ACK`、`_SIGNAL_OWNED_GROUP_ONLY`、`_SENTINEL_NOT_SIGNALLED`、`_UNRELATED_SESSION_STILL_RUNNING`；`H6_SCENARIO_BORROWED_GROUP_UNTOUCHED`（修前就綠） | 紅：`H6_SCENARIO_OWNED_GROUP_DRAINED` | — |
| 15 | (l) 共用 5 秒期限；逾時又清不完仍判失敗 | `tests/test_scenario_cleanup_contract.py:148-197` `H6_SCENARIO_CLEANUP_SHARED_DEADLINE`：替身讓帶頭者那次等待用掉 4 秒、群組一直有存活成員；斷言拋出失敗、`:189` 清理等待只記到一次 5 秒（替身只記第一次清理等待，修前也是一次 5 秒）、群組屏障只用剩下的期限（`:190` 探查一次、`:191` 假時鐘不超過 105）、`:192` 程序都已結束。另有 `:187` 碼值是清理失敗那個碼、`:188` 訊息含 cleanup，比條文嚴，屬實作細節 | 紅停在 `:187` 碼值斷言（修前回逾時那個碼；修前也是失敗）。**條文層級沒有修前紅**：測試副本依序拿掉 `:187`、`:188`、`:190`（修前沒有群組屏障，探查 0 次），剩下的斷言修前照綠（`fixio/io7b/logs/pre-deadline-only.txt`）；驗證者加印的值是 `cleanup_waits [5] probes 0 now 104.0`（`vcode-io7/logs/pre-deadline-only.txt`）。原因：修前各步各自計時，但替身只記第一次等待。head 上它守群組屏障：突變屏障前重給 5 秒 → `5 != 1`（`fixio/io7b/logs/my9-contract-v7b.txt`） | T3 `I78L_SHARED_DEADLINE`：修前紅 `109.0 not less than or equal to 105.0`；它守等待與執行緒收尾，群組屏障重給 5 秒它照綠（`my9-T3v7b.txt`），那一步由左欄既有測試守 |
| 15 | (l) 正常完成但群組仍有存活成員 → 不回報通過 | 無直接測試，只有上面兩項間接覆蓋 | — | T3 `I78L_LIVE_MEMBER_NOT_PASS` |
| 15 | (l) Linux：無法觀察自建群組 → 判失敗 | 無 | — | T3 `I78L_SCAN_FAILURE_NOT_PASS`、`I78L_OWNER_UNOBSERVABLE_NOT_PASS` |
| 15 | (l) Linux：帶頭者身分不符就不送終止 | 無（前版列為「刻意不寫」，本版寫進條文） | — | T3 `I78L_REUSED_LEADER_NOT_SIGNALLED` |
| 15 | (l) 送入標準輸入的工作沒結束 → 判失敗（第五版新增） | 無 | — | T3 `I78L_WRITER_UNFINISHED_NOT_PASS` |
| 15 | (l) Linux：終止至多送一次（第五版新增） | 無 | — | T3 `I78L_SINGLE_TERMINATE`（逾時路徑；路徑對照 `T3_TIMEOUT_PATH_CONTROL` 是獨立測試，不掛 I78） |
| — | 物理理由 | 不可測，不列 | — | — |

## 六、只有探針的句子與候選測試清單

前版「只有探針、沒有具名測試」的句子，本版都轉成候選測試。另外，(l) 的共用期限雖有既有具名測試，但條文層級沒有修前紅（第五節片 15），第七版驗證後補 T3 `I78L_SHARED_DEADLINE`。檔案在 `/tmp/claude-0/-home-user-geometry-axiom/0956dffb-6196-51b6-92f4-1795c1c4dacb/scratchpad/fixio/candidate-tests/`。**沒有提交**；核可哪幾款，就把對應的候選交給 #549。

放置與證據影響：
- Python 與 C 放 `tests/integration/`，不放 `tests/` 頂層。橋接裁判的雜湊 `tests/mutation_bridge.py:142-151` 只收 `tests/*.py`、`tests/*.c`（不遞迴）；`tests/mutate.py:1036` 的 `oracle_hash` 只收 `run_tests.py` 與場景檔。放子目錄不會讓既有突變收據過期。
- JS 併進 `tests/test_write_safety.js`（#549 自己的檔，已由 `tests/suites.d/node__write-safety.json` 登錄），不新增 `tests/*.js`，不必改 `run_all.py`。
- 這只說候選測試本身。條文落地時登錄執行器版本對那一步（第八節步驟 5）必然改 `tests/` 頂層的 `*.py`，既有突變收據會過期，與候選放哪裡無關。
- 新的 Python 檔要另寫 `tests/suites.d/py__*.json` 才會被 runner 收進來。這一步沒做：`run_all.py` 在 head 就停在既有錯誤，無法驗證登錄。需要維護方。

| 編號 | 檔案 | 款 | 具名斷言 | head | 紅（實跑） |
|---|---|---|---|---|---|
| T1 | `integration/test_io_readback_contract.py`＋`io_readback_model_harness.c`＋`io_readback_bridge_harness.c` | (a) | `I78A_MODEL_{NONZERO_EXIT,NOT_SUCCESS,VISIBLE_ERROR,NO_SCENE,NO_SNAPSHOT}`（create、write、ftell、rewind、malloc、read）；`I78A_BRIDGE_{FAIL_CLOSED,NO_TEXT,VISIBLE_ERROR,WORLD_UNCHANGED}`（ftell、rewind、malloc、read）；兩個對照組。不斷言任何診斷碼或狀態 | 4 OK（第五版，`fixio/io5/logs/green-T1v5b.txt`） | main 的 `web_bridge.c`＋`model_base.c` 換進來 → 橋接四個子測都紅 `I78A_BRIDGE_FAIL_CLOSED`（`red-T1v5-main.txt`；建模執行器那半修前就拒絕，在 main 也綠）；突變 `web_bridge.c:1068` 不查短讀 → `(fault='read')` `I78A_BRIDGE_FAIL_CLOSED`（`red-T1v5-read.txt`）；突變 `model_base.c:515` 不查讀取錯誤 → `I78A_MODEL_NONZERO_EXIT`（read，2 子測，`red-T1v5-modelread.txt`）。反向對照：`web_bridge.c:1083` 的碼值換成 CAPACITY、`model_base.c:497` 的狀態換成 INVALID，T1 都照綠（`codeswap-T1v5.txt`、`status-T1v5b.txt`），證明不驗碼與狀態 |
| T2 | `integration/test_atomic_nonregular_fifo.py`（沿用 `tests/atomic_output_harness.c`） | (c) | `I78C_FIFO_{REFUSAL,NOT_REPLACED,SAME_ENTRY,NO_TEMP_LEFT}` | 1 OK | 突變 `S_ISREG` 恆真（`fixio/io3/mut/atomic_isreg_mut_harness.c`）→ svg、scene 都 `(0, 0) != (1, 0)`；全程 `/dev/full` 綁到 `/dev/null`，FIFO 在暫存資料夾內 |
| T3 | `integration/test_scenario_cleanup_observation.py` | (l) | `I78L_LIVE_MEMBER_NOT_PASS`、`I78L_SCAN_FAILURE_NOT_PASS`、`I78L_OWNER_UNOBSERVABLE_NOT_PASS`、`I78L_REUSED_LEADER_NOT_SIGNALLED`、`I78L_REUSED_LEADER_NOT_PASS`、`I78L_WRITER_UNFINISHED_NOT_PASS`、`I78L_SINGLE_TERMINATE`、`I78L_SHARED_DEADLINE`（附 `_OBSERVED`、`_NOT_PASS`）；對照組 `I78L_CONTROL`；路徑對照 `T3_TIMEOUT_PATH_CONTROL`（獨立測試，不掛 I78）。`*_NOT_PASS` 只驗「沒有通過」，不驗碼與狀態 | 9 OK（第八版，`fixio/io8/logs/head-T3v8.txt`；另連跑 3 次全 OK，`rep1..3-T3v8.txt`） | 第八版在 `fixio/io8/logs/` 以自寫突變 `fixio/io8/mut8.py` 重跑修前、`scenario_verify.py:357`／`:361`、`:353`、`:301-302`（`stop_sent`）四種，紅的項目與下面第七版驗證後的結果相同（`m-{pre,join,wait,once}-T3v8.txt`）；逾時那個碼換掉 → 只有 `T3_TIMEOUT_PATH_CONTROL` 紅（`m-codeswap-T3v8.txt`）。以下第七版驗證後的結果都在 `fixio/io7b/logs/`，突變腳本 `fixio/io7b/mut7b.py`。換成 `991c76b2c^` 的 `scenario_verify.py` → 7 項紅（`red-T3v7b-pre.txt`；含 `109.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE`、`'PASS' == 'PASS' : I78L_WRITER_UNFINISHED_NOT_PASS`、`1 != 2 : I78L_SINGLE_TERMINATE`）；突變 `scenario_verify.py:357`、`:361` 執行緒收尾改回固定 1 秒 → 只有 `108.0 … : I78L_SHARED_DEADLINE` 紅（`red-T3v7b-join.txt`）；突變 `:353` 等帶頭者改回固定 5 秒 → 只有 `106.0 … : I78L_SHARED_DEADLINE` 紅（`red-T3v7b-wait.txt`）；突變 `:377` 只看讀取執行緒 → 只有 `I78L_WRITER_UNFINISHED_NOT_PASS` 紅（`red-T3v7b-writer.txt`）；突變刪 `:301-302` 的 `stop_sent` 檢查 → 只有 `1 != 2 : I78L_SINGLE_TERMINATE` 紅（`red-T3v7b-once.txt`）；突變 `:245-246` 拿掉身分核對 → 只有 `I78L_REUSED_LEADER_NOT_SIGNALLED` 紅（`red-T3v7b-identity.txt`）。反向對照：`:378` 換成另一個碼、狀態換成 INVALID，照綠（`codeswap-T3v7b.txt`；第六版 5 項紅，`fixio/io7/logs/codeswap-T3v6.txt`），證明不驗碼與狀態 |
| T4 | 併進 `tests/test_write_safety.js`（片段 `write_safety_additions.js`） | (f)、(h) | `I78F_PROJECT_REFUSED_BEFORE_WRITE_{PICKER,BUSY,SHELL_DRAFT}`（`I78F_PROJECT_REFUSAL_VISIBLE` 等）、`I78F_PROJECT_PICKER_CANCEL_IS_NOT_FAILURE`、`I78H_SCENE_DOWNLOAD_NEVER_CLAIMS_EXPORTED` | 44／44 | `9407edaf6^` 的 `reference-workspace.js` 與套 `units/F1.patch` 都是 3 項紅（`I78F_PROJECT_REFUSAL_VISIBLE`）；取消那項用突變（`AbortError` 改為拋錯）證明會紅；套 `units/F3.patch` 的 `app.js` 段 → `I78H_SCENE_NO_EXPORTED_CLAIM: ✓ 已匯出 canvas_export.scene` |

- 第五版從 T1 拿掉兩項：橋接的碼值斷言（第四版 `I78A_BRIDGE_IO_CODE`）與建模執行器的狀態斷言（`I78A_MODEL_UNSUPPORTED`）。(a) 不再規定碼與狀態，掛 `I78A` 名的斷言就不該驗它們。橋接碼值仍由 #549 的既有測試當實作細節釘住（第三節）。
- 第七版從 T3 拿掉碼值斷言，與 T1 一致：五項 `I78L_*_NOT_PASS` 由「等於清理失敗那個碼」改為「不是 `PASS`」（`assertNotEqual`，即 `_run_bounded` 拋出失敗）。逾時對照原名 `I78L_TIMEOUT_CONTROL`，改名 `T3_TIMEOUT_PATH_CONTROL`：它仍比對逾時那個碼，只用來確認 `I78L_SINGLE_TERMINATE` 確實走到逾時分支，不是 (l) 的要求，所以不掛 I78。這是 T3 裡唯一的碼值比對，屬實作細節。
- 第八版把路徑對照拆成獨立測試 `test_timeout_path_control`，與 `test_owned_group_is_terminated_at_most_once` 跑同一個逾時執行（共用 `timed_out_run`）。第七版它排在 `I78L_SINGLE_TERMINATE` 之前：逾時那個碼若被合法地改掉（條文不規定），終止次數那項會先在碼值上紅，沒跑到 `I78L_SINGLE_TERMINATE`（假紅）。實測把逾時那個碼換掉：第七版驗證後的 T3 紅在 `test_owned_group_is_terminated_at_most_once`（`fixio/io8/logs/m-codeswap-T3v7b.txt`）；第八版只有 `test_timeout_path_control` 紅，`I78L_SINGLE_TERMINATE` 綠（`m-codeswap-T3v8.txt`）。
- T1 整份屬單元 A；否決 A 時整份不交（第四節）。
- T3 只在 Linux 跑（`skipUnless`）。非 Linux 平台條文本來就不規定終止對象與次數。
- T3 的 `I78L_SHARED_DEADLINE`（第七版驗證後新增）：子程序 `time.sleep(30)`、逾時 0.3 秒，走逾時路徑。假時鐘從 100 起算；清理中每次等待帶頭者、每次收尾執行緒都記為用掉整段給的時間，每送一次終止記 1 秒（真的呼叫照常、很快返回）。各步共用一個 5 秒期限，清理就在 105 以前結束；任何一步重新給時間就超過。head 實測：等帶頭者 4 秒、三個執行緒各 0 秒，結束在 105.0。不斷言碼。群組屏障那一步這項測不到（測試時群組已清空），由既有 `H6_SCENARIO_CLEANUP_SHARED_DEADLINE` 守（第五節片 15）。
- T3 的 `I78L_WRITER_UNFINISHED_NOT_PASS` 以替身執行緒卡住寫入工作（子程序本身正常結束），約 1 秒。替身靠 `_run_bounded` 內部函式名 `write`（`target.__name__ == "write"`）認出寫入工作；程式改名時替身攔不到，這項會因為通過而變紅（假紅，不會假綠）。第七版已把這點寫進測試註解。`I78L_SINGLE_TERMINATE` 用 `time.sleep(30)` 子程序、逾時 0.3 秒，`killpg` 記錄後照常送出，不留存活程序；路徑對照另跑一次同樣的執行。
- 原始輸出：`fixio/io3/logs/`（`head-*`、`red-*`、`print_codes.txt`）；第五版 T1、T3 在 `fixio/io5/logs/`；第七版 T3 在 `fixio/io7/logs/`；第七版驗證後的 T3 與既有測試副本在 `fixio/io7b/logs/`；第八版 T3 在 `fixio/io8/logs/`。
- `all-candidates.patch` 第八版 SHA-256 `1a241f9023fea8497d765de62e464f1c3485796fafa5ab528e86bc413cc443f2`（第七版驗證後 `a89d2d48…a76e015b`，備份 `fixio/io8/all-candidates.v7b.patch`；第七版 `e3a9bf0a…e07a7c1`，備份 `fixio/io7b/all-candidates.v7.patch`；第五、六版 `ce657155…a7fe3b8`，備份 `fixio/io7/all-candidates.v6.patch`），從 head `991c76b2c` 起算，乾淨套用（`git apply --cached --check`）。與第七版同樣 6 個檔，只有 T3 不同。

## 七、核可後的落地工單（不是條文）

這些是程式工單，不寫進 `公理層.md`，也不是 I78 的要求：
- `model_base.c` 的錯誤 JSON 有 `clause` 欄。(a) 不規定 clause 欄，改不改都不違反 (a)。哪些步驟改指 `I78`、哪些留 `I33`，依下面「依 I33 檢討」的結果決定，本稿不先下判準（唯一不必等檢討的是執行器自己的 1 MiB 上限，依據見下）：
  - 檢討判為 I33 資源能力不足的步驟，留或改指 `I33`；其餘屬 (a) 的拒絕可改指 `I78`。
  - 目前寫 `I32` 的：`:497`（建立）、`:501`（寫出）、`:515`（讀取）、`:517`（關檔）。其中建立（EMFILE）、寫出（EFBIG 或磁碟空間不足 ENOSPC）、關檔（`:516` 的 `fclose` 送出緩衝內容時，同樣可能 ENOSPC）可能屬 I33（第三節「與 I33 的重疊」）。
  - 目前寫 `I33` 的 `:503-505` 把三件事併成一個條件：`ftell` 失敗、倒帶失敗、「超過 1 MiB」。超過 1 MiB 是建模執行器自己的容量上限（`:504` 的 `1024 * 1024`），留 `I33`。依據：I33:1607「容量與輸出精度不足時回報能力／容量錯誤」、I33:1608「已知合法輸入超出執行器資源／精度能力時為 UNSUPPORTED」。這一件不必等檢討：檢討要定的是執行時環境耗盡（記憶體、磁碟空間、檔案大小上限、檔案代號上限）算不算，執行器自己宣告的固定上限是 I33 的字面情形。`ftell` 失敗可能是位置超出 `long`（EOVERFLOW）。倒帶到位置 0 不會有位置溢位，但它算不算執行時環境耗盡，同樣看檢討結果。只有要讓其中一件改指 `I78` 時，才需要把條件拆開；拆不拆是程式取捨。
  - 目前寫 `I33` 的 `:508`（`malloc`）：記憶體不足算不算 I33「已知合法輸入超出執行器資源」，也看檢討結果。
- 橋接的拒絕（`web_bridge.c:1050`、`:1083`）沒有 `clause` 欄，不用改。
- 依 I33 檢討兩個執行器各失敗步驟的狀態與診斷碼（與 I78 核不核可無關）：
  - 範圍：橋接各步目前回同一個碼值；建模執行器回寫檔類、容量類、記憶體類三種（第一節片 12、第三節）。哪些該依 I33:1608 回 CAPACITY，取決於 I33「已知合法輸入超出執行器資源」包不包括執行時環境耗盡（記憶體、磁碟空間、檔案大小上限、檔案代號上限）。
  - 處置：先寫出判準。判準若要條文解釋，入 `決策佇列.md` 給使用者，不在程式裡自行決定。判準定了，碼不符的步驟另開 #549 工單改程式；提示文字照實寫失敗原因。
  - 為什麼保留這張、不刪：問題在 (a) 拿掉碼的要求之後仍然存在，刪掉會把它藏起來。第四版寫的「橋接 `malloc` 改回 CAPACITY」先下了判準，與 B1 指出的建立、寫出同屬資源耗盡不一致，所以改成先定判準。
- 否決 A 時：上述 `clause` 欄不改。橋接讀回四步失敗在否決後沒有具名測試，要不要以 R4 命名另補測試，由維護方決定。
- 若否決 (a)：上述 `clause` 欄都不改；I33 的檢討照樣要做。

## 八、核可後的落地步驟

先例：R09b 新增 I75–I77，由 PR #446 一次合進 main（merge `4d781c509`）。同一個 PR 內與條文相關的 commit 有六個：條文 `4423f5b76`、白話登記 `e06a329c5`、閱讀器重建 `686a17e68`、決策佇列核可紀錄 `1e4c8e332`、需求帳 `a22232528`、執行器公理版本對與採納鏈 `359ef2e19`；另有突變證據採納 `b94981131`。第五版只列前三個，漏了 `359ef2e19`：只做前三步，main 會紅，建模執行器也會拒絕每一個請求（見步驟 5）。I78 照做，全部步驟放在同一個 PR，不可只合前幾步。只有檔頭採納註記與先例不同：R09b 沒有加，本稿建議加，由使用者核可時決定（第三節）：
1. `公理層.md`：
   - 插入前，先把實際要插入的逐條 diff 給使用者看過並核可：條文全文、採納註記（若要加），以及部分核可時重排後的款次與刪改後的物理理由。依據 `AGENTS.md`「條文是驗收基準」：要改 `公理層.md` 必須使用者明示授權，並逐條 diff 給使用者看過。
   - 核可後，把條文原樣插入 `:2122`（I77 物理理由）之後、`:2124`（`## 三、推演規則`）之前，前後各空一行。採納註記也核可時，加在檔頭註記區最後一則（`:61-63`）之後，日期與原話照核可當天填寫。commit 訊息記核可出處與原話。
   - 部分核可時：核可哪幾款就只放哪幾款，款次依序重排，款內的交互引用（例如 (c) 的「(b) 與本款」）同步改；末行物理理由同步刪改，只講放進去的款（例如 (l) 被否決時，刪掉講驗證的末句）。重排後的全文不是使用者原先核可的那份，所以要放進上面的 diff，再給使用者核可一次；步驟 4 的核可紀錄記重排後的全文。第四、五節的款次對照與候選測試斷言名的款次字母（`I78F_`、`I78H_`、`I78L_` 等）同步改。
   - 為什麼重排、不保留空號：`公理層.md` 的字母款全部連號（main LF 版逐段掃過，沒有跳號），空號沒有先例；而且插入前本來就要給使用者看逐條 diff，重排後的全文併在同一次核可，不多一輪。代價是候選斷言名要改字母。
2. `geometry-guide/公理層-白話.md`：在 `## I77` 段（`公理層-白話.md:1442-1443`）之後、`## R59`（`公理層-白話.md:1445`）之前加一段：
   ```
   ## I78
   (尚無白話)
   ```
   先例：`e06a329c5` 為 D65–D67、I75–I77、R61–R63 九條都只寫「(尚無白話)」，不新增解釋文字。不加這段，`sync_axiom_reader.py:789-798` 會丟 `Missing plain explanations: I78`。
3. 重建正典閱讀器並驗證（`AGENTS.md`「公理層閱讀器」、`geometry-guide/READER-BUILD.md`），三條都跑：
   ```
   python3 geometry-guide/sync_axiom_reader.py
   python3 geometry-guide/sync_axiom_reader.py --check
   python3 tests/test_axiom_reader.py
   ```
   `--check` 不會重建，要先跑第一條。不手改 `公理層-閱讀器.html`。
4. `決策佇列.md`：在當天的使用者決定標題下登錄核可紀錄（先例 `1e4c8e332`）。紀錄要寫核可範圍、原話與出處；步驟 5 的採納鏈會逐字比對這一則（先例：`tests/test_domain_decoupling_adoption.py:775-791` 的 `R09B_DECISION_HEADING`、`R09B_APPROVAL_RECORD`），所以文字定稿後不能再改。
5. 登錄執行器公理版本對與採納鏈（先例 `359ef2e19`，13 檔 +6908／−35）：
   - 為什麼必要：建模執行器每次建包都比對 `公理層.md` 的 LF SHA-256（`geometry-core/modeling/__init__.py:215-216`），不符就丟 `UNSUPPORTED`／`AXIOM_VERSION`「Axiom source changed without a corresponding executor version」；採納鏈測試要求現行條文逐位元等於最後一次核可的版本（`tests/test_domain_decoupling_adoption.py:798-800`，`R09B_APPROVED_SOURCE`）。
   - 驗證者實跑（`vio5c/logs/`，本稿讀過 log，沒重跑）：在 main 的檔案副本只做步驟 1–3，`sync_axiom_reader.py` 與 `--check` 都 exit 0、`test_axiom_reader.py` `Ran 53 tests … OK`（`land-sync.txt`、`land-check.txt`、`land-test.txt`）；但 `test_modeling_runtime -k hash` 由 `OK` 變成 `FAILED (errors=6)`（`base-runtime-hash.txt` → `land-runtime-hash.txt`），`test_domain_decoupling_adoption` 由 20 OK 變成 `FAILED (failures=6)`，都是 `R09B_APPROVED_SOURCE`（`base-adoption.txt` → `land-adoption.txt`）。
   - 要改的（照 `359ef2e19` 的範圍）：
     - `geometry-core/modeling/__init__.py:19-20`：`AXIOM_REVISION` 改為步驟 1 的 commit，`AXIOM_SHA256` 改為其 LF SHA-256。現行版本對（`4423f5b76…`、`480708e9…`）移進一個新的前版集合，並照先例加進所有版本閘的聯集（`CARD_REFERENCE_AXIOM_VERSIONS`、`_accepted_axiom_versions`、`verify_package` 各來源年代閘）。I78 不新增建模能力，`CAPABILITIES` 不變。
     - 採納鏈：`tests/test_domain_decoupling_adoption.py` 加一層 I78 疊層（先逆推回 R09b 的 blob `3d30411c…`，再走既有守門）；差異檔 `tests/fixtures/i78-approved-delta.json` 由新的產生器（比照 `tests/make_r09b_approved_delta.py`）從核可原文機械推出。
     - 相容與來源釘：`tests/test_engineering_model_compatibility.py`、`tests/fixtures/q38j-b-native-model.json`（以 `tests/q38j_profile_fixture.py` 重產）、`tests/mutation_r14_repeat_panel.py` 的 `AXIOM_BLOB`；`geometry-core/card-reference/run_axiom_mutations.py` 的 V05 字串（照抄 `CARD_REFERENCE_AXIOM_VERSIONS` 那行，新集合加進聯集就要跟著改）與其架構 exclusion 片段的 `sha256` pin（`geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-core/card-reference/run_axiom_mutations.py.json`）。
     - 落地時先在 main 上 `git grep` 現行版本對的三個值（`4423f5b76`、`480708e9b2547b`、`3d30411cc29bd`），逐一確認。今天 main 上的命中檔：`modeling/__init__.py`、`test_domain_decoupling_adoption.py`、`test_engineering_model_compatibility.py`、`mutation_r14_repeat_panel.py`、`fixtures/q38j-b-native-model.json`（重產），以及 `make_r09b_approved_delta.py`、`fixtures/r09b-approved-delta.json`（R09b 那層的產物，不改）、`公理層-閱讀器.html`（步驟 3 重建）、`需求帳.md`（步驟 8）。V05 字串不含這三個值，grep 找不到，要另看。
   - 證據影響：這一步必然改 `tests/` 頂層的 `*.py`。橋接裁判的雜湊（`tests/mutation_bridge.py:142-151` 的 `oracle_hash`）收 `tests/*.py`，任一檔變動，既有突變收據就過期。先例在 `359ef2e19` 之後另以 `b94981131` 採納重跑的突變與架構證據。重跑要派 GitHub workflow：需要維護方。
6. 算 `公理層.md` 的雜湊或比對前，先把 CRLF 正規化成 LF（步驟 5 的版本對也照這個算）。
7. 依核可結果，把對應的候選測試交給 #549（第六節），撤回被否決的單元（第四節），開第七節的工單。
8. 需求帳與進度回報照 `AGENTS.md` 寫層級（先例 `a22232528`：條文採納記為 L2，產品另計）。條文採納不等於功能完成：#549 未進 main 前不得宣稱支援。

實跑範圍：本稿沒有親自實跑。`公理層.md` 不能改。驗證者在 main 的檔案副本試過步驟 1–3（結果見步驟 5）；步驟 4、5 沒有人試過，一次能不能全綠未查證。
