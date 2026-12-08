# R05／F4b 第一片：計量集合與明示同件

## 一頁摘要

本文件整理本片的實作及驗收邊界，**不是新規格，也不修改公理**。唯一行為基準是 PR #540 固定 head `b3b21eb8216b717e6723cc310628b4047021bafe` 的 `公理層.md`。以下行號均先以 CRLF → LF 正規化；該檔 LF SHA-256 為 `1ad22e43f20db11e1305c95f376151129e6323ba859320ebb3602b49884b1594`。

| 項目 | 本片邊界 |
|---|---|
| 使用者要解決的問題 | 同一來源角材可同時出現在現行 World 及保存模型；使用者明示它們為同一件後只計一次。相同名稱、尺寸、內容或座標不能自動歸併。 |
| 資料來源 | 同一目前專案、同一選定方案內的普通 D7 已放置角材。模型限 ordinary-plan 的明選 timber root，須經既有完整模型驗證及 input/result 雙端 native candidate 核對。 |
| 計量單位 | 每個通過全量核對的 itemKey 恰一件；代表與其他表示只是同件別名，沒有自由數量倍數。 |
| 身分與內容 | K3 證明 timber 與 placement 的存在期；原生完整定義及有效值分開核對。兩者都成立後，仍須使用者明示同件或排除重複表示。 |
| 交付方式 | T → P，原生來源核對與 CLI 接線。這片不新增 App 入口，不以原生／CLI 通過冒稱 L4。 |
| 相依與合併 | 疊在 #540 上；**#540 未進 main 前，本片 PR 不得合併**。只推本包指定分支，不合併、不刪分支。 |
| 舊能力 | `/1` 請求、完整輸出、CSV 及保存行為不變；舊檔不自動升級、建立計量集合或補寫歷史記號。 |
| 差分界線 | `/1` 完整 bytes 回歸；共同合法且排序對齊的單表示案例，另比 `/2` 與 `/1` 共用裁切本體 bytes。`/2` 必備追溯欄位另驗，不能宣稱完整 wire／CSV 與 `/1` 相同。 |
| 層級 | 規格已核可；[實作草稿 PR #575](https://github.com/ZhiQiYang/geometry-axiom/pull/575) 為 L2。未合併不記 L3，未提供並實走 App 入口不記 L4，未經使用者驗收不記 L5。 |

### 原生、Node 與 CLI 的實際分工

基底的 `geometry-web/cutting-plan.js` 是可由 Node 載入的宿主適配器：接同次原生讀取、沿用角材料單導出，再呼叫 `geometry-app/application.js` 的固定木工裁切策略。`geometry-templates/woodworking/cutting.js` 是 JavaScript 固定木工策略，共用 `geometry-core/interval-allocation.js` 的區間驗證。K3 記號的配發與正式 World 身分帳由 C 原生核心處理，實作位於 `geometry-app/native/identity_ledger.inc`。

因此「原生來源已驗」與「全部新邏輯寫在 C」是不同敘述。本片的 Node CLI 以 `geometry-app/takeoff_native.py` 擁有隔離的既有 C bridge，取得正式 `source-inspect`、`identity-read`、`references` 及 candidate 讀取；模型經既有 `scenario_verify`／`space_modeling` 完整重播。`geometry-web/timber-takeoff-native.js` 固定來源、核對 K3 及雙軸內容；`geometry-app/cutting-plan2.js` 接固定 W 策略並產生 `/2` 追溯欄位。這些 H 適配器不以 caller 的 `continuous` 布林值、mesh 或自填尺寸代替原生核對，也不宣稱新邏輯全寫在 C。

`geometry-app/cutting-plan2-cli.js` 提供 `capabilities`、`inspect`、`solve`、`csv`。輸入 schema 為 `cutting-plan2-request/1`；可明列 owner、scene、models、settings、takeoff，也可用 `--project` 從完整專案的所選保存方案取得 scene、models 及附件。後者不允許請求另外夾帶這三項。CLI 消費已保存或手動明列的 schema 宣告；本片沒有新增 App 操作、pin 擷取精靈或附件編輯畫面。CSV 每次重新走完整原生取得流程，只接受當次 COMPLETE，不接受保存方案作輸入。

## 契約對照：哪些行為可由條文推出

| 條文／LF 行 | 實作與驗收要求 |
|---|---|
| D49，977–982 | `/1` 一次一個計量世界；同一 typed timber id 聯集去重，不同 id 分件；不跨世界猜同一實物。 |
| D49，983–987 | `/2` 明選一份集合；全量核對後每個 itemKey 一件。只限同目前專案及選定方案的普通 D7；來源為 live 或 ordinary-plan 明選角材。 |
| D49，988–993 | L、A、B 及材料末端取原生資料，不重算幾何長度、端面或來源查找鏈。 |
| D⟨T1⟩，995–996 | 每專案至多一份專案層附件；它保存納入、排除及同件宣告，不是 World、幾何定義、加工紀錄或跨專案實物身分。 |
| D⟨T1⟩，997–998 | itemKey 為非零 uint32；每件有限表示清單及其中一個明選代表，沒有數量倍數。高水位只增不減，不因復原、重做、刪除或取消重用已發出的 key；0 表示耗盡。 |
| D⟨T1⟩，999–1001 | 表示保存來源種類、typed timber root、承載面與完整 pin；模型另保存紀錄識別及所核對版本內容指紋。指紋只用來發現內容變更，不能代替身分。 |
| D⟨T1⟩，1002 | 納入及排除表示各列一次；代表須屬該件；一表示不可同屬兩件，亦不可同時納入與排除。 |
| D⟨T1⟩，1003 | 只有完整來源身分相同、內容一致才能明示同件；不建立拆分、複製、加工或方案之間的物件沿革。 |
| D⟨T1⟩，1004–1005 | 只保存宣告與來源 pin，不保存幾何副本、方案、通過旗標或執行期權杖。編輯整份驗證、一步專案歷史；無內容差異不 dirty、不增歷史。 |
| I⟨T1⟩(a)，1988–1990 | 模型過完整驗證及 input/result 雙端 native candidate 核對；不從 mesh、名稱、尺寸或座標推導 root。排除種類明確回 UNSUPPORTED。 |
| I⟨T1⟩(b)，1991–1993 | 全部納入表示的 timber 與 placement pin 對目前 World 都須 continuous；本流程不自動啟用身分帳、不補模型記號、不自動改指。 |
| I⟨T1⟩(c)，1994–1997 | 逐表示核對完整定義與有效值兩軸，包含 A、B、L、材料末端、方向、面、定位、精確支承及原生提供的被引用來源定義；代表不能遮蔽別名失敗。 |
| I⟨T1⟩(d)，1998–2002 | 比完整 tuple：專案、typed timber 鍵及記號、typed placement 鍵及記號；再驗內容一致。相同來源未歸併或分兩 key 時不得 COMPLETE。另一實際配置須有獨立原生實例。 |
| I⟨T1⟩(e)，2003–2005 | 提交／載入驗 schema、欄位型別、key、代表、清單及容量；格式合法但來源已變可保留待核對；超限拒絕、不截斷。 |
| I⟨T1⟩(f)，2006–2009 | 固定 context、方案、revision、附件及設定；使用同次原生資料與模型 exact record bytes。取消、關閉、改選、來源／紀錄變動及遲到回覆使結果失效；排除宣告仍受新鮮度守門。 |
| R47，2808–2824 | 請求檢查 → 固定與核對來源 → 逐表示導出及按 itemKey 歸併 → 件數容量 → 空範圍 → 材料與配料 → 超長 → 缺設定 → 排料。失敗不產部分完成需求。 |
| R48，2826–2834 | 確定性排料不變；等長 `/1` 按 timber id、`/2` 按 itemKey。範圍／列／選取順序不能改結果。 |
| R50，2842–2856 | `/2` 匯出前重核全來源；輸出集合及來源讀取集合指紋、itemKey、代表及完整別名。別名不展開成額外需求；只有 COMPLETE 可匯出。 |

### K3 的身分與內容不能混用

D59（1216–1225）、D62（1253–1263）及 R57（2937–2945）要求完整 pin 包含專案、typed key 與 incarnation。五態依 R57 順序判定：unknown、conflict、absent、replaced、continuous。continuous 只證明存在期；完整定義及有效值兩軸仍須分別核對。局部投影或閉包一致，不可冒稱完整內容一致（D62，1255–1257）。

合法舊模型的來源身分根可省略既有格式允許的 `definitionPin`，本流程不補寫此欄位，仍以本次宣告的兩軸 pin、完整模型驗證及雙端原生內容核對；若保存了該可選 pin 就必須一致，缺少必要 incarnation 記號仍為 INCOMPLETE，不能把內容指紋當成身分證明（D62，1254–1257；I⟨T1⟩(b)–(c)，1991–1997）。

I72（2200–2203）要求模型來源快照、交換包及幾何隔離輸入使用去身分 dump。模型的身分 pin 存在來源紀錄中，不能把 identity 行寫回 base_scene 充當證明。

itemKey 與 K3 記號是不同配號規則：D⟨T1⟩（998）規定已發出 itemKey 不因取消重用；D61（1248）及 R56（2936）規定原生預覽／取消不配發存在期記號，不可共用一套回收策略。

## 拒絕代碼逐句對照

### 公理已固定的名稱

下表是既有及新條文明列的碼；不是宣稱本片全部路徑已實作。程式中若以冒號附加原生細碼，仍須保留具型別的原因，不能比對錯誤文字。

| 狀態／代碼 | 觸發條件與句子位置 |
|---|---|
| UNSUPPORTED／WORLD_KIND | `/1` 非 live 或未支援世界種類，含保存模型快照；I59(a)，1966–1967。 |
| INVALID／SCOPE_STALE | 明選 id 不存在或不在指定面；I59(b)，1971–1972。 |
| INCOMPLETE／SCOPE_EMPTY | 導出成功但範圍沒有需求件，不靜默丟棄；I59(b)，1973。 |
| INCOMPLETE／ROW_NOT_READY ＋原細碼 | 既有角材料單導出失敗，使用具型別失敗碼；I59(c)，1974。 |
| UNSUPPORTED／NATIVE_CAPABILITY | 原生回覆缺材料末端欄位；I59(d)，1975。 |
| INCOMPLETE／MATERIAL_UNRESOLVED | 綁定末端為空、有效值無法求值；I59(d)，1976。 |
| INCOMPLETE／MATERIAL_MIXED | A/B 分屬不同材料版本，或只有一邊是材料版本；I59(d)，1977。 |
| INCOMPLETE／MATERIAL_FINGERPRINT_MISMATCH | 同材料 id/version 的原材指紋不同；I59(e)，1980。 |
| INCOMPLETE／STOCK_SECTION_MISMATCH | 已設定材料鍵相同但截面不符；I59(e)，1981。 |
| INCOMPLETE／NO_STOCK | 其餘無法配到原材的情形；I59(e)，1982。 |
| UNSUPPORTED／CAPACITY | 範圍／需求件超明示容量；新附件件、表示、模型、bytes、節點超限亦拒絕；I59(f)，1984；I⟨T1⟩(e)，2005；I33，1693–1695。 |
| INCOMPLETE／DUPLICATE_SOURCE_NEEDS_REVIEW | 相同完整來源的多表示尚未明示歸併，或分列兩個 itemKey；I⟨T1⟩(d)，1999–2000。 |
| INCOMPLETE／WORLD_UNREADABLE | `/1` 計量世界原生讀取失敗；R47(1)，2811。 |
| INVALID／OVER_LENGTH | C 超全部可用原材；a 未設時 L 已超 M；I61，2028–2030。 |
| INCOMPLETE／MISSING_SETTING | k、a、r_min 任一未設定；R47(4)，2821。 |
| INCOMPLETE／REMNANT_EXHAUSTED | 本次確定性排料未能放入，不能宣稱不存在可行方案；I61，2031–2032。 |

### 宣告與保存細碼

以下是實際產品碼，不是公理新增名詞。表中的 LF 句子授權拒絕情形；細碼只標示發生位置。宣告模組直接拋具型別錯誤；reader 將其彙整為 INVALID，容量則為 UNSUPPORTED。完整專案格式及未知附件仍沿 `project-store.js`／`feature-attachments.js` 的既有拒絕介面，不另造一套文字解析器。

| 實際細碼 | 對應句子與拒絕情形 |
|---|---|
| `TAKEOFF_CAPACITY` | I⟨T1⟩(e)，2005；I33，1693–1695：件、表示、模型、bytes、節點、深度超明示上限。 |
| `TAKEOFF_JSON` | I⟨T1⟩(e)，2003：不能形成有限 plain JSON 的欄位，含非有限數值、循環、getter、稀疏陣列及額外原型資料。 |
| `TAKEOFF_INVALID` | D⟨T1⟩，995–1004；I⟨T1⟩(e)，2003；I62，2041：schema／根欄位不完整、未知或包含不得保存的資料。 |
| `TAKEOFF_MEMBER` | D⟨T1⟩，999–1001；I⟨T1⟩(e)，2003：表示的來源型別、專案／方案、兩根、記號、兩軸 pin 或模型紀錄 pin 不合法。 |
| `TAKEOFF_DUPLICATE_MEMBER` | D⟨T1⟩，1002：同一表示重複、同屬兩件或同時納入及排除。 |
| `TAKEOFF_ITEM` | D⟨T1⟩，997–998；I⟨T1⟩(e)，2003：itemKey 非正 uint32、重複、超越高水位或表示清單不合法。 |
| `TAKEOFF_REPRESENTATIVE` | D⟨T1⟩，997／1002：代表不屬於該件明列表示。 |
| `TAKEOFF_OWNER` | D49，985；D⟨T1⟩，995／998–1000：附件、轉換或配號 owner 不屬目前專案／方案；不同專案不能混用高水位。 |
| `TAKEOFF_KEY_HIGHWATER` | D⟨T1⟩，998：宣告轉換試圖降低已觀察高水位。 |
| `TAKEOFF_KEY_REUSE` | D⟨T1⟩，998：轉換重新加入已發出、但前一宣告未持有的 key。 |
| `TAKEOFF_KEY_EXHAUSTED` | D⟨T1⟩，998：高水位為 0 時仍要求新 key；不回繞。 |
| `TAKEOFF_RESERVATION_REQUIRED` | D⟨T1⟩，998：首次 prepare 要輸出真 key，卻未提供可跨取消持有的 owner reservation。這是實作配號守門，不增加使用者的產品義務。 |

### 原生取得、K3 與模型核對細碼

下表 owner 為 `timber-takeoff-native.js`，涉及原生 transport 的碼亦由 `takeoff_native.py`／CLI 使用。沒有另外列出的狀態為 INCOMPLETE；`TAKEOFF_DOCUMENT_INVALID` 為 INVALID；來源種類及 context 超範圍為 UNSUPPORTED。判斷先保留 R57：缺失或重建根不會被錯誤改報為普通選取失效；兩根 continuous 而明選角材不在指定面時，依 I59(b) 使用 INVALID／SCOPE_STALE。

| 實際細碼 | 對應句子與拒絕情形 |
|---|---|
| `TAKEOFF_READER_UNAVAILABLE` | I59(a)，1969；I32／I62，2036：宿主未提供完整的原生、模型驗證或料單適配器，不建立可求值 session。 |
| `TAKEOFF_DOCUMENT_INVALID` | I⟨T1⟩(e)，2003；D⟨T1⟩，1004：宣告未能通過完整格式驗證。保留能取得的宣告型別碼。 |
| `TAKEOFF_CONTEXT_UNAVAILABLE` | I⟨T1⟩(f)，2006–2007：目前 context／方案／revision 不能固定。 |
| `TAKEOFF_CONTEXT_OUTSIDE_SCOPE` | D49，985；I⟨T1⟩(a)，1988／1990：不同目前專案、方案或選定保存方案不存在。 |
| `TAKEOFF_SOURCE_KIND_UNSUPPORTED` | D49，985–987；I⟨T1⟩(a)，1990：未知來源、非 typed timber 或非 placement。 |
| `TAKEOFF_OWNED_UNSUPPORTED` | I⟨T1⟩(a)，1990：角材帶 assembly owner，不是首版普通 D7。 |
| `TAKEOFF_MODEL_KIND_UNSUPPORTED` | I⟨T1⟩(a)，1988–1990：非 ordinary-plan 明選角材、faces＋timbers、profile-run 或 owned 模型。 |
| `TAKEOFF_TYPED_ROOT_UNPROVEN` | D⟨T1⟩，999；I⟨T1⟩(a)，1989：原生候選無法證明該 typed key，不能由 mesh 或座標推導。 |
| `TAKEOFF_NATIVE_READ_INCOMPLETE`、`TAKEOFF_NATIVE_READ_INVALID`、`TAKEOFF_NATIVE_READ_FAILED` | R47(1)，2813–2815；I⟨T1⟩(f)，2006–2007：來源讀取缺完整標記、格式不可信、失敗、逾時或程序中斷，不形成完成需求。 |
| `TAKEOFF_MIXED_NATIVE_READ` | R47，2824；I⟨T1⟩(f)，2007：source、identity、references 或支承回覆不是同次原生資料。 |
| `TAKEOFF_SOURCE_NOT_CONTINUOUS` | I⟨T1⟩(b)，1991–1993；R57，2937–2944：逐表示保存 timber、placement 的五態於 `detail.roots`；未知、conflict、absent、replaced 均不以內容相同補證。 |
| `TAKEOFF_DECLARATION_PIN_CHANGED` | D⟨T1⟩，1001；I⟨T1⟩(c)，1994–1997：保存的定義 pin 或有效值 pin 與本次原生根不同。 |
| `TAKEOFF_ORDINARY_ROW_UNPROVEN`、`TAKEOFF_EXACT_ROW_UNPROVEN` | D49，985／988；I⟨T1⟩(c)，1995：料單列的 ordinary 所有權、兩根、整數 A/B/L 或精確支承不能核對。 |
| `TAKEOFF_SUPPORT_READ_MISMATCH` | I⟨T1⟩(c)，1995；R47，2824：料單支承與同次 source graph 不同。 |
| `TAKEOFF_DIMENSION_SOURCES_INCOMPLETE`、`TAKEOFF_MATERIAL_TERMINAL_INVALID` | D49，989–993；I⟨T1⟩(c)，1995–1996：尺寸目標、原生有效值、具型別來源／末端資料不能完整核對；缺末端欄位另用 NATIVE_CAPABILITY，空末端另用 MATERIAL_UNRESOLVED。 |
| `TAKEOFF_SOURCE_CLOSURE_INCOMPLETE` | I⟨T1⟩(c)，1996：原生提供的被引用來源定義閉包不完整；不以相同有效值掩蓋。 |
| `TAKEOFF_NATIVE_ROW_MISSING` | I59(c)，1974；R47(2)，2817：明選根沒有恰一筆可核對的原生料單列。 |
| `TAKEOFF_MODEL_OWNER_UNAVAILABLE`、`TAKEOFF_MODEL_OWNER_AMBIGUOUS`、`TAKEOFF_MODEL_MISSING` | I⟨T1⟩(f)，2006–2007；R50，2846：模型 owner 清單不可固定、同紀錄識別不唯一或已移除。 |
| `TAKEOFF_MODEL_IDENTITY_MISSING`、`TAKEOFF_MODEL_SOURCE_IDENTITY_CHANGED` | D⟨T1⟩，1000；D62，1254–1257；I⟨T1⟩(b)–(c)，1991–1997：模型缺必要根來源身分、存在期不符，或已保存的可選 `definitionPin` 與原生定義不符；合法舊根省略此可選欄位不單因此拒絕，也不補歷史記號。 |
| `TAKEOFF_MODEL_REPLAY_MISMATCH` | I⟨T1⟩(a)，1988–1989；R47(1)，2814–2815：既有完整模型驗證或原生重播未通過，保留原生細碼與原因。 |
| `TAKEOFF_MODEL_TIMBERS_UNAVAILABLE`、`TAKEOFF_MODEL_RESULT_PIN` | I⟨T1⟩(a)，1988–1989：result 沒有原始角材定義候選，或其 source hash 不符，不能用 mesh 代替。 |
| `TAKEOFF_MODEL_DUAL_READ_MISMATCH`、`TAKEOFF_MODEL_DUAL_ROW_MISMATCH` | I⟨T1⟩(a)，1988–1989；R47(1)，2815：input/result 的候選、完整根、兩軸內容、來源閉包或料單列不一致。 |
| `TAKEOFF_MODEL_RECORD_CHANGED` | D⟨T1⟩，1000；I⟨T1⟩(f)，2007：所核對模型 exact record bytes 不再符合宣告版本 pin。 |
| `TAKEOFF_MODEL_INPUT_ROOT`、`TAKEOFF_MODEL_ROW_MISSING` | D49，986；I⟨T1⟩(a)，1989：表示不屬模型明選 timber／placement，或不能取得唯一明選料單列。 |
| `TAKEOFF_SOURCE_CONTENT_CHANGED` | I⟨T1⟩(c)，1994–1997：模型與目前 World 的兩軸、具型別來源、精確支承或原生列不同。 |
| `TAKEOFF_GROUP_SOURCE_MISMATCH` | D⟨T1⟩，1003；I⟨T1⟩(c)–(d)，1997–2001：同件表示的完整身分不同；本片回 INCOMPLETE，不能成為需求。 |
| `TAKEOFF_REPRESENTATION_UNVERIFIED`、`TAKEOFF_REPRESENTATIVE_UNAVAILABLE` | I59(a)，1970；I⟨T1⟩(c)，1997；R47(1)，2815：某表示未過完整核對，或代表不能從已核對表示取得；不挑其他成功列產部分方案。 |
| `TAKEOFF_READ_STALE`、`TAKEOFF_NATIVE_READ_CHANGED` | I⟨T1⟩(f)，2006–2008；R47，2824；R50，2845–2847：context、revision、宣告、紀錄 owner／bytes、原生資料、執行器 receipt、來源檔或取消世代前後不一致。 |
| `TAKEOFF_FINGERPRINT_FAILED` | R50，2852–2853；I⟨T1⟩(f)，2007：無法建立完整集合／來源讀取集合追溯指紋，不發完成授權。 |

相同來源未處理重複，依明文回 INCOMPLETE／DUPLICATE_SOURCE_NEEDS_REVIEW；與不同完整來源硬塞同件的 `TAKEOFF_GROUP_SOURCE_MISMATCH` 分開。多原因整體狀態按 INVALID > UNSUPPORTED > INCOMPLETE，保留逐表示診斷，清空完成 `items` 與件數（I62，2044／2047）。成功取得的原始觀察列只供診斷，不當部分方案。

### 規劃器與 CLI 邊界細碼

CLI 的檔案／程序錯誤是傳輸失敗，stderr 的 `ERROR` 不是 D24 的方案狀態；正常求值才回 EMPTY、COMPLETE、INVALID、UNSUPPORTED 或 INCOMPLETE。以下每碼仍列出它所保護的條文句子，不把命令列旗標或 OS I/O 錯誤冒稱公理明列的產品診斷。

| 實際細碼 | 對應句子與拒絕情形 |
|---|---|
| `TAKEOFF_READ_INVALID` | R47(1)–(2)，2813–2818；I⟨T1⟩(f)，2008：讀取 schema、證據、件數或原生尺寸不一致，規劃器不接收。 |
| `TAKEOFF_PLAN_INVALID` | I62，2047；R50，2850–2854：非 COMPLETE 或缺完整追溯的 `/2` 方案不得驗證／匯出。 |
| `TAKEOFF_PLAN_TRACE` | D⟨T1⟩，997／1002–1003；I⟨T1⟩(d)，1998–2002；R50，2852–2854：件 key、代表、完整別名、同件身分／pin 或跨件來源一致性不成立。 |
| `DEMAND_IDENTITY`、`CONSERVATION`（沿用 W） | D49，983–984；R48／R49，2826–2840：按 itemKey 確認需求恰一次及精確區間守恆；同一 W 策略保留 `/1` 的 typed timber 身分分支。 |
| `TAKEOFF_CLI_ARGUMENT` | I⟨T1⟩(f)，2006；R50，2847：CLI 沒有唯一明確的動作／來源或把輸出路徑用於非匯出動作，尚未形成求值請求。 |
| `TAKEOFF_REQUEST_INVALID` | D49，983／987；D⟨T1⟩，1004；I⟨T1⟩(e)–(f)，2003／2006：請求 schema、owner、settings 不完整，混用新集合與舊 scopes，或向保存專案額外夾帶 scene／models／takeoff。 |
| `TAKEOFF_INPUT_UNREADABLE` | R47(1)，2813–2815；I⟨T1⟩(f)，2006：無法取得完整、固定的來源請求或專案檔。 |
| `TAKEOFF_NATIVE_PROTOCOL_INVALID` | I⟨T1⟩(f)，2006／2009；R47，2824：隔離原生讀取協定的 JSON、欄位、id、狀態或操作不合法；不提供編輯、啟用或匯入命令。 |
| `TAKEOFF_OUTPUT_CONFLICT` | I⟨T1⟩(f)，2009：匯出目標與來源請求／完整專案同路徑，會改寫來源，拒絕。 |
| `TAKEOFF_OUTPUT_FAILED` | R50，2847：CSV 暫存、原子寫入或清理失敗，不宣稱已成功匯出。 |
| `TAKEOFF_CSV_REQUIRES_COMPLETE` | I62，2047：只有 COMPLETE 可匯出；失敗保留方案狀態及診斷。 |
| `TAKEOFF_CLI_FAILED` | I⟨T1⟩(f)，2008；I62，2047：尚無專門型別碼的宿主例外使命令失敗，不產完成方案或 CSV。 |

`CAPACITY`、`NATIVE_CAPABILITY`、`ROW_NOT_READY:<原生型別碼>` 及材料／排料碼沿上表固定條文；完整模型驗證所傳出的原生細碼保留在 detail，不從錯誤文字反推型別。CLI 的請求、回覆、scene、archive、模型紀錄數及附件上限由 `capabilities` 輸出；超限不截斷後聲稱完成。

## 舊檔相容與保存邊界

I62（2036–2048）已足以決定舊檔處理，不需另擬自動升級政策：

1. 只有舊裁切設定的專案沿原 `/1` 路徑讀寫；既有請求、輸出、CSV 及保存行為不變。
2. 不因讀取舊檔而建立計量集合、要求啟用 K3，或向舊模型補寫歷史記號。
3. 含新附件才要求 timber-takeoff-sets/1，完整保存宣告與 itemKey 高水位。未知必要能力或 schema 整份拒絕。
4. 格式合法而來源已變的附件可保留為待核對；冷開不自動改指、刪列或標 COMPLETE（I⟨T1⟩，2003–2004）。
5. 方案快照保留附件，切換方案後重新核對。D⟨T1⟩ 不進 World、場景 dump、D25 或 definition-import。

本片附件 kind 為 `timber-takeoff-sets`、schema／能力為 `timber-takeoff-sets/1`；含附件才選 `geometry-canvas/21` 並要求新能力。文件保存 `projectScope`、`scenario`、`nextItemKey`、`items`、`excluded`；每個 item 只有 key、members、representative。live／model member 保存兩根及兩軸 pin，model 再保存 recordId／recordSha256。名稱、尺寸及幾何副本不在宣告 schema。上限為 64 件、128 表示、8 模型、128 KiB、4096 JSON 節點及深度 12。

Node 載入完整附件 owner；現行 App 未加入新的 script。沒有 `GeometryTimberTakeoff` 的 browser 仍可載入舊 `feature-attachments`／`project-store`，不宣告新能力、不把 `/21` 列為支援格式；遇新附件仍拒絕整份。`readForImport` 先完整驗證來源，再建立不攜帶計量宣告的 definition-import 投影；完整 `unpack` 的來源仍保留附件，不能將此投影稱作完整保存。

### 配號、取消與歷史的實際 API

`createReservation(savedDeclaration)` 建立宿主持有的配號 owner；`prepare(previous, proposal, {reservation})` 為 null key 配號並整份驗證。**只要回傳了真 key，reservation 高水位就已前進**，丟棄候選不退回；`0` 始終維持耗盡。原宣告不因 prepare 改寫。`preserveHighwater(savedDeclaration, reservation.highwater())` 能在沒有提交候選的情況下保存取消後的高水位；runtime reservation 本身不保存，也不是通過來源核對的 token。

`ContextHistory` 保留它實際看過的附件高水位，復原、重做或刪除宣告時保留空 tombstone；完整專案及方案快照保存該值。**它不自動接收尚未提交候選的 reservation。** 宿主須把同一 reservation 綁在正確的專案／方案 owner，跨 frame replacement 仍持有，在保存前以 `preserveHighwater` 合入；換 context 不得從較舊宣告重新配號。以同一 previous 物件為鍵的隱含 reservation 只供穩定物件呼叫端相容，不能代替這個生命週期責任。App 的取消、歷史、frame 替換及保存接線仍是後續片，本片不宣稱它已完成。

欄位名稱、編碼及指紋演算法是以上條文之下的技術選擇；D62（1257）沒有另規定編碼。既有 W5 候選只作程式起點，本片的 T → P 與產品讀回另留原始證據。

## T → P 與差分邊界

先提交測試並取得具名行為失敗及原始輸出，再提供產品實作並以同測試通過；初步實作中發現的具體風險，另先記錄紅、提交補強 T，再修正 P。各階段提交與原件見 [T → P 紀錄](evidence/s1/README.md)。沒有親自執行的測試標「未查證」；不得改舊 golden 或放寬斷言以取得綠燈。

差分分開驗：

- **`/1` 完整回歸：**基底與產品片的既有請求、完整輸出及 CSV 逐位元組相同；保存相容另以舊檔實測。
- **共同裁切本體：**同次 live World、每來源一個表示、無重複來源，且 itemKey 與 timber id 的排序一致時，比對 `/2` 與 `/1` 共用裁切本體的序列化 bytes。
- **`/2` 專屬追溯：**按 R50 核對集合及來源集合指紋、itemKey、代表與完整別名，不刪這些欄位後聲稱完整輸出與 `/1` 相同。

必保留的非等價反例：

- 同來源 live 與 model 分列兩個 itemKey、未明示歸併時，`/2` 回 INCOMPLETE／DUPLICATE_SOURCE_NEEDS_REVIEW；不能套 `/1` 的同 id 聯集規則偷去重。
- 兩件等長而 itemKey 與 timber id 順序相反時，`/2` 按 itemKey，`/1` 按 timber id（R48，2827）。此差異是條文要求。

單元測試中的合成來源只能驗純函式邊界；聲稱原生來源已核對時，須另有 C 原生執行器、真 K3 帳及完整模型重播的原始讀回。

本片 storage 的同指令原始證據：新增 `test_r05_takeoff_storage.js` 四項先 4/4 行為失敗，P 後 4/4 通過；涵蓋取消不重用、uint32 耗盡、舊 browser 未裝 owner 及 definition-import 不攜帶附件。`test_r05_cutting_plan2.js` 的宣告／canonical／高水位／容量／完整保存／舊檔／未知 schema／ContextHistory 八項通過。六份既有保存與裁切套件最初 68/69，唯一失敗是固定 `supportedFormats` 預期只列到 `/20`；經授權只將全等期待名單精確增加 `/21`，同指令達 69/69、零 skip。舊 `/1` golden 未改，沒有刪除或放寬斷言。

上述 raw 已保存於 [本片證據目錄](evidence/s1/README.md)：`storage-T-red.log`、`storage-P-green.log`、`declarations-and-layering-P-green.log`、`storage-existing-format-red.log`（68/69）與 `storage-existing-P-green.log`（69/69）。不能以這些 storage 綠燈代替原生重播或 App 驗收。

## App 後續片：一頁

以下是本片之後的接線及驗收工作，不是已交付功能，不新增條文。

| 後續片 | 一般使用者操作 | 必驗結果 |
|---|---|---|
| 來源選取與逐列核對 | 從既有料單／裁切流程明選 live 或 ordinary-plan 角材，查看來源、timber／placement 五態及兩軸內容變化。 | 資料來自正式原生及完整模型驗證；失敗不填 0，不藏在代表列後。 |
| 明示納入、排除與同件 | 將已證明同一完整來源的表示歸同件，或排除重複；相同尺寸不同來源仍分件。 | 預覽後明確確認；取消不改宣告；同來源未處理不能 COMPLETE。 |
| 附件歷史與完整保存 | 一步編輯、復原／重做；另存冷開及方案快照保留宣告、pin、高水位。 | 宿主持有 reservation 跨取消與 frame 替換，保存前合入高水位；來源已變仍可開成待核對；不保存 COMPLETE；未知能力整份拒絕。 |
| `/2` 方案畫面 | 以確認的 itemKey 求料單、裁切及所需新料支數，逐件回查代表及全部別名。 | 顯示「本次找到的方案」；別名不增加件數；全部來源過關才 COMPLETE。 |
| 匯出與競態 | 匯出含 `/2` 追溯欄位的精確 mm CSV。 | 匯出前全量重核；改選、關閉、取消、來源／紀錄改動及晚到回覆不產舊檔，同操作一份檔案。 |
| 真 App 驗收 | 1400 與 390 px 的一般入口完成上述流程。 | 原生／CLI 不冒稱 L4；實走的 App 切片才登錄 L4，使用者確認才 L5。 |

新增可見入口時依 AGENTS.md 的 UI 減重紀律寫明替換或合併了哪個既有入口。這一片不順帶加入 App 按鈕；App 接線與完整專案 UI 驗收仍須各自附可重跑操作與原始證據。

