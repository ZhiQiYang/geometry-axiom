# R03 組合研究：產品合流驗證與不可變配方

本文件屬 issue #492 工作包 Z2 的 **tests-only 研究交付**。`r03-composition/1` 是測試資料協定；不是新增產品模板、正式生成授權或 L4／L5 驗收。研究的幾何通過、舊 oracle 逐值相同、原生合法、App 操作及使用者驗收是不同證據，必須分別記錄。以下是後續產品合流時要補的工作；沒有把待跑項目寫成通過。

## 1. 固定來源與真實依賴

| 來源 | 本次固定完整 SHA | 實際範圍與來源定位 |
|---|---|---|
| main | `f9c911cb17028e1fac633f15a0823f839de00ede` | 本 Z2 唯一補丁基底；現有矩形 `/1`、`/2` 及 Policy A 參考。[v1 宣告與共同域](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/geometry-templates/woodworking/native/flat_ceiling.h#L17-L18)、[v2 宣告](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/geometry-templates/woodworking/native/flat_ceiling_jig.h#L1-L11) |
| PR #477 | `22e4f85d0e076034ee083fb183c6a9f1a708de7a` | `/3` 有限單凹口 L 形產品；診斷 oracle 的 U 形能力不是產品能力。[descriptor](https://github.com/ZhiQiYang/geometry-axiom/blob/22e4f85d0e076034ee083fb183c6a9f1a708de7a/geometry-templates/woodworking/native/flat_ceiling_notch.h#L1-L11)、[原交付](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7229419783) |
| PR #478 | `233097379ecdb4873fa67939686c3bdcfbf7fe30` | 原生 R1 是 `flat-ceiling-rbutt/1`，仍不支援 FT02。該 head 沒有新的 App 配方／工作區入口。[descriptor](https://github.com/ZhiQiYang/geometry-axiom/blob/233097379ecdb4873fa67939686c3bdcfbf7fe30/geometry-templates/woodworking/native/flat_ceiling_rbutt.h#L1-L9)、[原交付](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7229806609)、[worker](https://github.com/ZhiQiYang/geometry-axiom/issues/455#issuecomment-7230246506) |
| PR #483 | `07d5c6e8572fe9ffc003e4885ccd5c7874a500aa` | **Q 已退片，此 head 只有退件證據，沒有 `/4` 產品。** 研究原件取自 [Q T/P 索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7229966888)；[固定 head 的阻擋原文](https://github.com/ZhiQiYang/geometry-axiom/blob/07d5c6e8572fe9ffc003e4885ccd5c7874a500aa/evidence/t49-r03q-p2055/README.md) |
| PR #488 | `ad3d5e4d33270aa1918b8872763d6ce7a6dbcba1` | **C1 已退片，此 head 沒有單柱產品。** 相對下列 #468 實際基底只有退件紀錄。[C1 T/P 索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7237870102)、[阻擋原文](https://github.com/ZhiQiYang/geometry-axiom/blob/ad3d5e4d33270aa1918b8872763d6ce7a6dbcba1/evidence/t58-x5-c1/README.md) |
| #488 原交付依賴的 PR #468 | `077a3aba9e09d9bc43fdc38bef4ab537a4fefe88` | C1 原件實際套用的 E1／N1 基底，提供人工 RC 紀錄、確認、修訂、研究 adapter 與專案附件保存；不是本 Z2 基底。[worker 對實際基底與退片的說明](https://github.com/ZhiQiYang/geometry-axiom/issues/455#issuecomment-7238782022) |

Z2 不依賴 #468 的產品碼，也不把人工資料 adapter 當正式 RC 身分證明。將來重出 C1 時，須另固定當次 #468／main 來源，核目前 typed RC 的六個 AABB 端點、明選框架、紀錄修訂及專案附件；數值相符仍不是 N3 採用／延續收據。若 #468 改動，上述轉接、候選新鮮度、附件歷史及冷開測試須跟著重跑，不能只換補丁的 base 標籤。

## 2. 版本 tuple 決定能力，不能用版本數大小推定

以下是固定來源的描述，不是把退片重新登記成可用產品。tuple 必含 `id`、`version`、`policyFingerprint` 三欄；傳輸協定如 `framing-template-read/2` 是另一種版本，不能與 generator version 混用。

| 完整模板身分 | policyFingerprint | 不可改寫的能力／拒絕域 |
|---|---|---|
| `flat-ceiling`, `1` | `21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83` | 矩形、無孔柱樑、無退縫；ceil 記號必須與固定治具含尾段處理逐點相同，不同就拒絕。它不是任意均分版本。 |
| `flat-ceiling`, `2` | `3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58` | 矩形固定治具；無孔柱樑、無 FT02、無 R-butt；與末端相撞才合併末兩步。 |
| `flat-ceiling`, `3`（#477） | `8d734a5128ac6e9e7ed486dbd7f86fc22997bb9a0f38cefd2ad314ecf14f87fc` | 矩形／單凹口 L；無孔柱樑；無退縫、R-butt、補位或併料；不能因診斷 oracle 能處理 U 而擴大入口。 |
| `flat-ceiling-rbutt`, `1`（#478） | `2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7` | 矩形固定治具、有限主支側向貼合；原板縫不動；仍無 FT02／孔柱樑。原生交付不等於 App 已接線。 |
| `flat-ceiling`, `4`（退回的 Q 候選） | `48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225` | 矩形零或一個普通矩形孔；輕型孔避骨不加框，較大孔以既有完整主支承接四框；設備拒絕；無退縫、R-butt、柱樑。 |
| `flat-ceiling-rc-column`, `1`（第 05 片，依 R⟨FT2⟩ 重做） | `0d996e5ee5f0ff98faa8d57120bc6a434e122d03948408c08b2d075c642cfe53` | 無孔矩形、固定框架、w／min_piece=27；零或多根互離獨立柱，每邊一支完整柱邊料（平行 primary、垂直 secondary）；主支穿柱或碰柱邊料回 MAIN_COLUMN_CONFLICT，柱邊料放不下回 COLUMN_EDGE_NO_ROOM；無普通孔、退縫、R-butt、補位。G 只在條文一致處比對。 |

建議未來以固定 tuple 對應**唯讀能力表**：房型、普通孔用途、RC 類型與層模型、記號政策、退縫與 R-butt、容量、來源／保存能力各自明列。請求超出能力就具名拒絕，不選最大 version 或靜默換 family。新組合能力須取得自己的完整身分及指紋；它可共用幾何計算，不能回頭改舊 tuple 的語意。

配方與舊專案遵守 [D／I／R⟨FT1⟩ 1028–1040 行](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1028-L1040)：保存意圖、固定 tuple、合法預設及來源槽，不保存生成結果、trace、token 或通過旗標。schema 可讀但 generator 不可用時原樣唯讀；能力／schema 不支援或已知 tuple 錯 pin 時整份載入前拒絕，原專案不變。換版應建立明示的新意圖、重選來源並重新完整預覽確認；冷開、undo、redo 不得自動搜尋或升級。

## 3. 各片合流後要補的產品證據

每列的原生逐值、bridge 拒絕與 UI／交易證據都要在**同一合流 head** 重跑。只保留舊 worker 綠燈不能證明新組合；本表沒有要求現有窄版本接受超域輸入。

| 來源 | 原生逐值與來源 | 必須保持的拒絕／零寫入 | App 及既有阻擋 |
|---|---|---|---|
| main `/1` | 3740×2000 共同域33支，逐支 kind、role、priority、方向、footprint、料長、8頂點／高度、記號來源與排序；與固定 oracle 比，不能只數支數。 | 3740×3301 記號政策不同仍拒絕；超域孔柱、錯 pin、未知來源、容量不足不得取得可確認候選。 | 舊配方與已有輸出放在同專案，新增其他版本後仍不改；1400／390 各驗取消、確認、歷史與冷開。 |
| main `/2` | 3740×3301 的53支及末兩步3117等既有向量；四起角×兩板向，奇數 gap、負原點另核來源。 | 3700需退縫、3720真R43不足等舊拒絕不得為了組合而改綠；ring 旋轉／反向的既有缺陷要記為 characterization，不改稱新合法性政策。 | 舊 `/1`、`/2` 共存；切入口及取消不換 tuple、不殘留別次候選。 |
| #477 `/3` | L 與矩形退化、凹角延伸與 custom3／4、同一名義板多連通片；原始 row metadata 與順序、正式衍生邊來源均核對。 | U、普通孔、柱樑及需要退縫／補位／併料的配置保持此版拒絕；不可把 bbox 填回缺角。 | 兩寬真 UI 照 `/3` 實際入口走；切回 `/2` 保留原配方及原拒絕域。L＋孔／柱是研究組合，未列入此版授權。 |
| #478 R1 | 3709×2000 主支 shift +1，原 seam3667不動；分清原縫中心與移後實際中心。核 signed k、guideId、offset、所有副支與兩側真板承靠；另用3713／gap3核X=40/4與41/4，不得四捨五入。 | 3700 FT02、非矩形、孔柱樑及主支互貼超域維持具名拒絕；原生完整R43仍是必要裁判。 | 該固定 head 只有原生／bridge，**App入口待接線**。接線前兩寬只能核現有入口不誤宣告新能力；接線後才跑成功路徑，不把 HTTP 通過寫成 UI 通過。 |
| #483 Q 重出後 | 零孔53／light53／large58共同向量；真孔板材差集、header3／trimmer4／residual5、原記號／板縫 anchor、derived edge-key；340接受／341拒絕；普通孔永不取得 RC 主支終止權。 | 設備、跨主支、欠完整主支承接、框碰主支、短件、超跨、非矩形／多孔等依原候選 scope 拒絕；world、附件、歷史皆零變。 | **先修 P2055 seed 的 session 路徑。** v2種子必經正常 begin／bind preview 再確認，不以 raw fetch 預覽後借 App confirm。原報告停在兩寬迴圈之前，不能寫成 `/4` 兩寬已過。 |
| #488 C1 重出後 | 真 typed RC＋N1當次輸入與六端點核對；74支共同例，柱側整支 primary／2、柱帽 secondary／3，原4根main不變；真衍生邊鍵與全部來源均核。 | 跨main、柱帽碰記號、需補位、柱側間距不足、單層柱、其他有效RC、過期紀錄／來源等保持有限域拒絕。遠處或相切RC不能全World禁用。 | **先修 P2056 `UNDO_WHOLE_COLUMN_GROUP`。** 1400及隔離390都曾失敗：World恢復不等於附件正確。須完整重跑兩寬首跑；不可刪附件比較或只採隔離重跑綠燈。 |

原生逐值另需核 `world_revalidate`、實際 wood footprint 等值和 R43 真雙板縫；來源位置相同不能代替合法引用。Q/C1 原有比對常用 identity-free 排序視圖；本 Z2 的 ordered raw 對照另保留全部 metadata。兩種比較強度要寫清楚，不能宣稱排序後相同就已驗正式來源鏈。

## 4. 每個成功路徑共用的兩寬交易清單

每個正式支援的模板在 1400 px 與390 px都做以下核對；只取得 HTTP／Node 或 CDP測試結果時，不能稱使用者已驗收。實際入口名稱從當次 App 擷取，報告不得沿用不存在的按鈕名稱。

1. **新鮮來源與進場：** 同一 head 建置服務並確認 fresh；新專案及含舊 `/1`、`/2` 配方的專案各跑。明選完成面、材料固定版本、X來源、框架、用途／RC；記錄畫面入口與選取值，不靠猜ID或最大ID建立新面。
2. **預覽、取消及租約：** 預覽與取消前後比完整 World、配方、相關附件、修訂與歷史。切面、切專案、改來源、重開工作區與第二 owner 競爭時，舊候選失效；晚到結果只取消原token，不能取消新owner的候選。非持有人確認必須拒絕且零寫入。
3. **完整確認一次：** 只有綁定本次來源／owner／revision的完整候選可確認。一次確認提交整組，歷史只增一筆；重複確認或傳輸結果未知時依原回執查核，不重建第二組。缺料、部分板片、子候選綠燈都不能變成可確認成功。
4. **復原與重做：** 同時比場景與專案附件，不能只比 dump。確認前、確認後、undo後、redo後各保存明確期望快照；原本未改的N1附件在四點保持一致，較早保存的配方不得被整組骨架undo一併抹掉。等待已有歷史操作完成條件後續行，不用放寬時限、刪斷言或重跑碰運氣。
5. **保存與真正冷開：** 寫出完整專案，換新服務程序及新瀏覽器profile再開；保存的 tuple、pin、字面輸入、來源引用與正式物件逐值相同。載入期間 generatorInvocations=0、沒有 generate請求；候選／租約不復活。錯pin、未知required capability或損壞附件整份載入前拒絕，原專案保持原狀。
6. **可見與可用：** 兩寬均讀得到完整預覽表、料長／移位與拒絕理由，可取消及確認；確認／redo／冷開後實物、一般尺寸／來源檢視一致。若入口未接、板片看不到、保存路徑只能下載後備，按實得結果記未驗／卡點，不提升到OS原生對話框、Windows或實體觸控通過。

這些檢查對應 [I⟨FT1⟩整體候選及零寫入](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1031-L1040)；沒有新增一套交易語意。

## 5. 合流交叉案例與應見結果

| 交互 | 必須拆開的正反例／觀察 |
|---|---|
| #477＋#478 | L／凹角×FT02 none／ft02×R-butt false／true；none需退縫就具名拒絕，不能漏關P182後偷偷移縫。研究可排的L＋R-butt仍不能以既有 `/3` 或R1身分確認。 |
| #477＋Q | 同一L外環的無孔、板內light、有限large、凹角／真牆邊接觸；名義板被切成二片須保留二個連通片。原 `/3` 拒孔與Q候選拒非矩形的結果均保留，新組合另案取得能力。 |
| Q＋C1 | 同一footprint分別作普通孔和正式RC柱；前者不能讓main在室內斷開，後者沿既定FT03可終止／分段。柱＋孔同時存在時，按實際capability回拒絕，不把兩個局部綠燈相乘為正式成功。 |
| #478＋C1／L | 先按有效縫建立完整幾何，再驗主支整段側移；某一段可貼但另一段會碰料時不得整支硬移，亦不得切主支來躲碰撞。P182偏好是否已獨立證明須另列，不能信trace自己宣告。 |
| 高度與障礙 | 樑底2539相切／2538侵1mm、板層only／木層only柱、遠處RC、未明選RC及真正兩層柱。R41逐層正厚相交，不由名稱或平面bbox猜層。 |
| 幾何邊界 | 孔框淨跨340／341、料長26／27、角材邊接觸／侵1mm、精確X=10／10.25、四起角×兩板向×gap2／3；結果逐值比較，不只比支數與總面積。 |
| 舊專案與合流 | 同專案同時保有 `/1`、`/2` 舊配方、各新tuple及已確認物件；新增／刪除一個配方不動別版輸出。未知generator唯讀與錯pin整份拒絕分開測；冷開不升版或重跑搜尋。 |

Policy A 的固定治具、柱處理、FT02及既定偏好已有採納限制，見 [決策佇列第51行](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/決策佇列.md#L51)。不得引用 PROPOSAL 的歷史待決文字重新把這些已定項目列為待拍板；若要改偏好或累積退距，須清楚列出相對既定決定的變更。舊oracle的3720短縫橋接綠燈亦不取消 [R43真裁片連續承靠](https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L2618-L2635) 的現行拒絕。

## 6. 普通孔與設備：未擴大採納的完整候選

以下供後續具名設計審查，不修改公理、不要求本次立即回答。Q的有限工作包授權不等於G研究的全部FTG1條款已入SSOT，更不等於任意L／柱／退縫組合已獲產品授權。本包只有顯式 `opening_rule=g_research` 才研究孔規則；所有結果 `product_authorized=false`，設備仍拒絕產品能力。`opening_rule=reject` 不生成可確認孔候選。

### 6.1 輕型孔的局部免框

**選項A，建議：具名有限豁免。** 必須明選 `light_recessed` 及用途依據；孔嚴格位於同一名義板內，與全部木材無正面積交疊，與真外牆、有效RC、其他孔沒有邊或點接觸。只豁免模板研究規則對這個普通孔自身孔邊的加框要求；原main、副支、板縫、RC邊與其他板邊的義務全部保留，不改一般SSOT。任何條件不成立就拒絕，不自行改分類、移孔或改起鋪。用途文字僅證明輸入，不證明燈具重量、固定強度或施工可行。

**選項B：新組合域不提供免框。** 所有普通孔進有限四框規則；放不下完整四框、短於最短料或缺真實支承就明拒。這個選項縮小可生成域，但不能反改Q舊候選身分的既定用途；若採用須使用不同完整tuple，並將light與large輸入的變化公開列出。

建議A的理由是保留可明確測量的有限幾何條件與原Q用途區分，同時讓豁免作用域可被獨立checker逐真邊驗證；不是由面積小自行推成免框。

### 6.2 較大開口的有限四框

**選項A，建議：固定現有主支間的局部框。** 孔兩側必有既有完整primary，涵蓋孔沿板長方向上下各外擴一個w的範圍；生成兩支secondary／3橫框與兩支custom／4孔側框，只裁相交secondary並保留原mark／seam來源，孔側殘段為custom／5。不得截main、借RC身份、移縫或改原點。所有新增／殘段均驗最短料、端面實接觸、priority、碰撞、真X承靠及連續淨跨上限；任一失敗整組拒絕。多孔互相影響也驗完整最終集合，不能各自通過後直接相加。

**選項B：另增明選替代排向流程。** 在A無解時，僅列出其他起鋪角／板長方向的完整候選及變化，由使用者明選後重新預覽確認；禁止默換角度、移孔或以普通孔切斷main。這需要另外定義候選列舉、偏好呈現、來源新鮮度及保存意圖，不能偷放進原Q或本次研究flag。

建議先採A作可驗證有限能力，B另片處理。這不代表A能處理所有現場開口，也不把拒絕域寫成公理禁止。

### 6.3 重量設備與獨立吊掛

**選項A，建議維持：產品一律拒絕承載設備。** `loaded_equipment` 可保留研究用開口幾何及外部吊掛聲明，結果必標 `structural_verified=false`，不得產生可確認的設備承載候選。聲明、圖片、anchor名稱或完整四框都不補足尚未建立的吊筋、錨固、載重與固定能力。

**選項B：先定正式獨立支承能力再接線。** 必須先明定 typed 支承／連接來源、所需幾何與工程輸入、來源有效期、缺值及矛盾拒絕、設備荷載與原木骨架的責任界線、外部核可證據如何保存與作廢。只有所需能力完整且逐項核可後，才由新的模板tuple明示提供此流程。一般R43承靠不得升稱承重或固定強度已驗證；純描述文字仍不能作為正式通過收據。

本包採A的研究隔離行為。這項待設計能力不阻擋本次tests-only oracle交付，也不授權補填未知工程值。

## 7. 合流收據的最低可追溯內容

每個結果記固定 base／head、真來源／tuple／pin、完整命令、結束碼、首跑關鍵輸出、兩寬各自結果及未到達的步驟；具名撤回保存綠／撤回紅／還原綠的0／1／0，錯誤須命中指定斷言，載入、逾時或編譯錯誤不算預期紅。保留原先失敗與隔離診斷，不用後一次綠覆寫第一次紅。

新suite／canvas段先維持pending量測；計數、成本、來源身分及Mutation evidence等收據由既有正式producer／workflow產生並原樣導入。若合流改了driver來源閉包，重新正式量測；不手填成本、重寫hash、減少斷言或延長既有時限。新head完成前，本表所列產品／App／冷開項目均屬**待驗**。
