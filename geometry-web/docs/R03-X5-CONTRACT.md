# R03 Y2：單一內柱 C1 完整重出

> H2 重建：下文保留 #520 原交付契約與歷史驗收紀錄。H2 的實跑結果以 issue #205 逐片留言所列完整 SHA 與輸出為準；原紀錄不表示本樹已驗。未列出的驗收項目一律未驗，Chromium 狀態須另列。

本文件對應 [#495 工作包 Y2](https://github.com/ZhiQiYang/geometry-axiom/issues/495)、
[#454 共同規則](https://github.com/ZhiQiYang/geometry-axiom/issues/454)，取代 #488 已退回的 C1。
這是尚未套用的完整 T／P；本機實跑不將需求帳提高為 L2、L3、L4 或 L5。
公理層是唯一行為準則，沒有修改條文。

本片保留原 C1 的有限產品範圍、原 G 逐支裁判、完整原生合法性、取消零寫入、
確認一筆歷史、完整附件還原及保存重開。原交付的多面研究與提案沒有夾入本次包。

## 1. 固定基底與必要依賴

- main：`8d1134c2219964f151e51df096c4914fe7e7c79b`。
- 必要 N1／E1 來源：#468 head `42333c5433dce642886f8fe8e9920c4dd7dc0371`。
- 可重現來源 S：保留 main 相對 #468 多出的六個 worker／workflow 檔，再取上述 #468 的83個非 evidence 變更。
  S tree 為 `e6f52319d99986dedb25b874f6adf9d649076fc2`；
  本機 S commit 為 `bc3d79e96853feac3070c577b79ea72c2063b844`。
- 交付包 `dependency-paths.txt` 與 `source-manifest.json` 列完整路徑、
  來源 Git blob、bytes、SHA-256；`source-bootstrap.py` 從兩個精確 Git ref 重建 S。
  依賴內容不再重包成 C1 patch。T 對 S；P 對 S＋完整 T。
- S 是明列依賴的來源樹，不宣稱普通 merge 自動無衝突，也不替任何歷史收據續綠。

必要運行接點為 `reconstruction-data.js`、`reconstruction-values.js`、
`reconstruction-rc-adapter.js`、`woodworking/reconstruction-rc.js`、
`feature-attachments.js`、`project-store.js`、`reference-workspace.js`，
以及現有 reconstruction UI／app／index／runtime 接線。
83檔包含該依賴本身的完整測試、文件與登錄來源，以免拆出另一套無驗證的N1；
它們不是83個新的C1產品檔，也不被本片宣稱已正式完成 census 或成本採入。
新的五格式 A01／A02 needle 與 `P4635` 夾具保留上述 head 的實際 bytes，
不得用 #488／舊 #468 的三格式 needle 或舊 P4635 代替。

新模板身分保持 `flat-ceiling-rc-column/1`；
policyFingerprint 為 `c168340bcb42fda02fc7b5207db0e33ee08a5d404153b731a5e568ed9091dbbf`。
既有 `flat-ceiling/1`、`flat-ceiling/2` 不升版。未知身分維持不可生成；
專案重開按正式定義和附件還原，不重跑模板搜尋。

## 2. SSOT 推論與明報有限域

規範來源：[固定公理層](https://github.com/ZhiQiYang/geometry-axiom/blob/8d1134c2219964f151e51df096c4914fe7e7c79b/公理層.md)、
[固定 framing PROPOSAL](https://github.com/ZhiQiYang/geometry-axiom/blob/8d1134c2219964f151e51df096c4914fe7e7c79b/geometry-core/framing-template/PROPOSAL.md)、
[政策 A 核可及其限制](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7057036248)。
本文件使用條文摘要，不把 GitHub 轉述冒作使用者逐字原話。

| 條文 | 對本片的約束 |
|---|---|
| D13／D14、D51c | 正式 RC 是 typed 物件；人工補資料不得靠名稱、bbox 或空高度猜正式身分／位置 |
| D7、I13、R6 | 正式角材保存 at-face／at-line 等來源，長度由合法跨距求得；G rect／length 只作預期比較 |
| D15／I19 | RC 接觸面與優先級是幾何端擋資格，不能升稱固定件、錨固或承重證明 |
| D17／I21、I20 | 一個主支方向；boundary／secondary 與主支垂直；boundary 僅適格真外環固定段 |
| I19 例外三、R6(d)、D16a | 短外牆階的既定例外不能擴成柱帽、primary 或衍生面 boundary-pair；本片沒有使用 boundary-pair |
| D41／I53／R41 | 板層與木層分別按正厚相交判定；相切不扣；來源保留明選 typed RC |
| R43 | 每個試排只算自己衍生宿主的材；不得跨面借承接 |
| I8／I8a、FT1、I55 | 完整候選求值與原子確認，失敗／取消／過期不得局部寫入；保存普通已確認定義 |

X5 摘要的主骨不可切要求，與已採 FT03 在真 RC 柱處終止／分段的例外，若被理解成
全面規則會不一致。現行 PROPOSAL §2.0 FT03 已取代 §2.1 的舊式全面拒絕。
本片選兩者共同子域：**柱在既有主支之間，不碰、不截斷既有 main**。
這沒有刪除真 RC 例外；跨主支柱須另明列摘要差異與完整原生表示，不在本片暗改。

本片範圍為四邊固定 RC 矩形、無普通孔、一根內柱、角材寬27／短料下限27。
完成面框架限定 XY 原點0、U=+X、V=+Y、N=+Z；不把 World 座標猜成任意面座標。
柱必須與板層及木層**各有正厚相交**，不要求貫穿每層的全部厚度。
僅碰一層、相切、跨主支、需退縫／R-butt、柱帽碰固定治具或縫上副支、需移位／補位、
新增柱側料碰其他平行料、不能保留最短料的情形均明報不在本片範圍，不能只交部分骨架。

另一個目前 RC 若在此面有效分層相交，單柱片明確拒絕，不默默略過或替使用者加入。
遠處／相切 RC 不構成全 World 禁用。這是有限產品入口的拒絕，不是新公理。

### 固定 G 參數域

原樣 G 要求 P/L/w/h/t/M/X/min_piece 為正整數、gap 為非負整數、w≤M、X≤w。
Policy A 在列舉任何主支縫前，另要求：

```text
floor(w/2) - floor(gap/2) >= X
ceil(w/2)  - ceil(gap/2)  >= X
```

否則是 `MAIN_BEARING_IMPOSSIBLE`。新柱 recipe 明守原 G 完整條件；既有 D44
門檻來源沒有被普遍收窄。每欄先經 D1 ±100000000 整數範圍；t、h 正值，故
C+t+h 的數學範圍亦落在 G 的 ±1000000000 內，原生 World 仍有自己的完整範圍檢查。

原 X5 預審的最小反例：300×300、柱 `[100,100,150,150]`，其餘參數同下節。
X12 時 G 完整可建8支且無內縫；X13 時 G conflict，但修正前 native 因 support=[]
而接受；X28 另超過 G 輸入域。這要求新 recipe 的全域守門，而不是一律拒絕空
support。N12／N14 固定此正反邊界；本輪重跑它們和具名來源撤回，
不把原預審的歷史結果當成本輪新執行。

## 3. N1、真來源、候選及保存

使用路徑是面設定→RC 柱第一片→保存配方→明選框架、固定板材、X 的 ParameterRef、
人工 RC 柱紀錄及目前正式 c<ID>→完整預覽→確認或取消。正式柱先走既有 RC 入口成立。
原有 `reconstruction-rc-adapter.js::toGInput(records, context)` 改為可由 App
載入的同一 UMD 模組；它的轉換函式沒有改成另一套 bbox／高度計算。

N1 本次 context 的 outer／layout／params／ceiling_z 由明選來源給定；板厚來自
固定材料版本，完成面高度來自框架，不由柱頂或房間 top 反推。原生檢查一筆完整
input／provenance、record id、六個 RC 端點及本次 context 全部精確相符。
record canonical SHA 和 snapshot 供本次新鮮度／回顯核對；
`worldIdentity=unproven` 與 `status=research-candidate` 保留原義。
**當前數值相符不是採用、永久身分配對、N3 receipt 或模型核對完成。**

H 同時釘 project context／revision／service session、完整 record 與本次來源。
非同步 SHA 完成後重驗；pending 期間禁止重選；晚到 preview 取消精確原 token。
確認只提交既有 candidate，未知 transport 結果只查原回執，不重送。
新柱 recipe 的成功回執 transaction_id 若不是本候選，保持 unknown，不能直接顯示 committed。

正式 finish 只引用明選 `c<ID>`。柱側／柱帽用實際 R41 derived host 的完整邊
枚舉 `dp_edge_key`、核唯一 resolve 後 at-face；外環同樣取實際 derived 邊，
不能沿用 source ring 的 e<i> 下標。循環起點或正反方向不應改幾何（N11八種排列）。
完整矩形柱的預期來源族是 `c<ID>:u-`、u+、v-、v+；來源分段總數改變時不得就近改綁。

正式結果只有普通 finish／fill／derived placement／grid／guide／timber／place。
柱側為 primary／2，柱帽雖然 G kind=boundary，正式角色仍是 secondary／3。
角材長度及8個頂點由原生來源求值；先完整 world_revalidate，再逐支比對 W、核R43。
preview／cancel 零寫入；confirm 一筆歷史；undo／redo 和 native scene 冷重放保留
普通來源。World 不存研究紀錄、recordFingerprint、模板生成狀態或假採用 receipt。
專案只保留配方意圖與原 N1 attachment；冷開不還原 runtime RC 綁定，不重跑生成。

## 4. G 原件與74支共同正例

原 X5 的 [G 原件索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7173437704)
固定下表來源；本輪直接驗證留存來源的 bytes／SHA，並重跑 checker、golden producer 與逐支掃描。
最小原樣測試集合在 `tests/r03_rc_column_oracle/`；provenance 列原留言、路徑、bytes與SHA。
沒有把 G 搬入產品核心、改原 pin 或複製歷史 receipt 當新結果。

| 原件 | SHA256 |
|---|---|
| 原 tar.xz，441744 bytes（歷史索引記載；本輪未重下載） | `4e694d3eb226318b8854aae9c197f0d4d38ced5a11ec71f37b711192d6bb8a9f` |
| obstacle_oracle.py | `40458176160c02a1c119bf791f1466512e9ba096965f79292cabb14c35c73f55` |
| obstacle_check.py | `e5a906eb986cab31485287235b838c51c829f3a1d976b4c5fcc02f9ec170ef26` |
| fixtures.py | `7f3b3ace0dfbc9dcc8e0a009c3519bf264df2dad2af63c70b1fe877695c2eb07` |
| repo原有 framing_oracle.py | `7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359` |

`api.py::evaluate(case)` 回完整原 G 結果與獨立 `independent_failures`。
checker 不匯入建構器、Policy A 或產品 helper。新 wrapper 只允許 RC 子域，
ordinary hole 仍明拒；原樣 fixture 保留歷史內容不等於採納其中所有新孔政策。
所有正式 T／研究所需依賴都在 repo，無外部暫存原件依賴。

共同正例：outer `[[0,0],[3740,0],[3740,3301],[0,3301]]`；A=x、兩軸min起；
P915、L1830、gap2、w27、h33、t6、M367、X8、min_piece27、C2500。
唯一 column `[1200,600,1650,1050]`、bottom0、top3000。
新跑 G 為 geometry_ok／buildable，獨立 checker 無違規，全部74支 z=2506..2539。

| 類別 | rect／數量 | 正式角色 |
|---|---|---|
| 上下真外環材 | `[0,0,3740,27]`、`[0,3274,3740,3301]` | boundary／1 |
| 柱帽 | `[1200,573,1650,600]`、`[1200,1050,1650,1077]` | secondary／3 |
| 柱側整支材 | `[1173,27,1200,3274]`、`[1650,27,1677,3274]`，各長3247 | primary／2 |
| 原有4支 main | x=903..930、1820..1847、2737..2764、3654..3681，y均27..3274 | primary／2，與無柱例完全相同 |
| 左右外牆平行材 | x=0..27、3713..3740，y=27..3274 | primary／2 |
| 其餘62支副支 | 原G完整輸出／literal fixture逐支列舉 | secondary／3 |

沒有 custom、boundary-pair 或柱面直接作主支端擋。兩根柱側全跨材先成立，帽材再由
真柱邊重疊篩選及兩側 primary 求得唯一跨距450。產品不保存上述 rect／length 作第二份真相。

## 5. P488-2 最小重現與 H 修復

根因是 `ContextHistory.restore` 先從快照複製附件，接著對 cutting／reconstruction
各做 filter＋push，將已存在的 owner 移到末端。原 P2056 的 World 比對成功，
附件各自內容也未遺失，但完整陣列次序已改；完整 deep equality 正確地拒絕。

定義推論：D51、R⟨FT1⟩ 要求還原專案附件；I63b 同 context 高水位不得倒退。
因此保留原高水位演算法，將算出的 owner value 寫回快照原槽位。只有原快照沒有該
owner、而既有高水位規則要求保留值時，才新增一筆；不新增業務排序或排序後比較。
cutting 的「只有裁切設定歷史還原宣告」判準、frame lease、分支與跨 context 規則不變。

T 內 `tests/fixtures/r03_rc_column_attachment_order.cjs` 是可獨立跑的最小 H 重現，
使用目前 #468 的公開資料 editor 建兩個真附件，包含已確認的距離備註。
它逐列印出確認前、確認後、復原前、復原後的完整附件記錄、kind、次序與歷史狀態。
確認後與復原前由實際快照深等證明相同。這支最小重現的 native 回覆明標 controlled，
不能冒充真 bridge。

同一 T 的 N15 由真 bridge 收 confirm／undo／redo／dump，再交正式 H ContextHistory；
附件仍屬 H，不捏造 C World 具有附件。舊 C1 P 的指定紅為
`X5_NATIVE_HOST_UNDO_WHOLE_COLUMN_GROUP`，修復後完整 World＋附件綠。
七項 H history 回歸含三 owner 六排列、local／core undo-redo、
abort／failure、缺席 owner、高水位分支與跨 context；每筆 record 深等且次序不變。

P2056 原來兩個合取項、20秒等待式與所有其他斷言保持原樣。只增加四時點原始快照，
不改成只比 World、不刪附件、不按 kind 排序。真 Chromium 在舊產品於1400第15條紅，
修復後同一完整段按1400→390完成39條，含74支逐值比對、取消、確認、復原／重做、
下載 .gcanvas 與新 document 的正式開檔；原首跑紅保留在本輪 raw。

## 6. 重跑與證據界線

完整命令、受控環境、cwd、exit、stdout／stderr及 SHA 位於交付證據包。
以下都是本地驗證，不是官方 CI 計數、成本或 ME／AE 收據。
具名來源撤回共七項：W三項、native三項、H slot preservation一項；
另以 #468 新完整 needle 執行原 A01–A06，不把零命中、編譯、匯入、timeout 或 signal 當 killed。

```sh
node tests/fixtures/r03_rc_column_attachment_order.cjs
node --test tests/test_framing_rc_column_session.js
PYTHONPATH=tests python3 -B -m unittest test_framing_template_rc_column -v
PYTHONPATH=tests python3 -B -m unittest test_framing_template_rc_column_w -v
python3 -B tests/diagnostics/generate_r03_rc_column_canvas.py --check
python3 -B tests/diagnostics/r03_rc_column_w.py --out /new/output/scan
python3 -B tests/diagnostics/r03_rc_column_w_withdrawals.py --out /new/output/withdrawals-W
python3 -B tests/diagnostics/r03_rc_column_native_withdrawals.py --out /new/output/withdrawals-native
python3 -B tests/diagnostics/r03_rc_column_history_withdrawal.py --out /new/output/withdrawals-history --bridge /fresh/bridge
python3 -B geometry-core/card-reference/run_archive_mutations.py --output /new/output/archive
GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P2056 node geometry-web/cdp_test.js
```

原生命令須明設 `GEOMETRY_TEST_BRIDGE` 為本次來源的 fresh binary；
真瀏覽器須有隔離服務、profile、feedback、TMPDIR 與 `runtime_version.py --probe` 的 fresh:true。
精確可重跑環境及版本以包內 command/result JSON 為準。

新增三份 suite 與 P2056 仍維持 candidate／pending-ci-census；正式 Native suite
measurement、Canvas section measurement 的 count／cost由套用端官方工具產生採入，
再跑 native六片與complete、canvas兩片與complete、正式ME／AE。
沒有手填數字、放寬時限、改既有golden或更新歷史byte pin來續綠。
新 P2056 自身的 exclusion 由原 fragment generator 產生，來源只綁本次新段。

與 #468 合流後，資料 schema、adapter、owner／高水位、runtime 路由、N1 fixture 與
五格式needle都要重核。#477、#478、Q重出、#469、#486的同檔接點須按最終heads逐區塊
合併並跑組合回歸；此包不自動開放孔、凹室、R-butt或多面與柱的組合。
本輪完整交集清單由交付索引列出。

未確認：正式CI與成本採入、最終跨PR合流全集、全新native服務與全新Chrome程序的專案冷開、
Windows／CRLF簽出、實體觸控／IME、OS原生選檔器、使用者L5、施工錨固與結構安全。
N1觀測由公開editor夾具準備；真正受測的來源選擇和操作走trusted CDP，
沒有宣稱整筆觀測由人工鍵盤輸入。一般派生宿主呈現的既有缺口不因C1局部通過而結案。
