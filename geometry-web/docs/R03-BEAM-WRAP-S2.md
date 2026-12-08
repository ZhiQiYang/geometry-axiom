# R03 包樑 S2：oracle 前置、現況與未完成項

核對日期：台北 2026-12-08。分支：`codex/r03-beam-wrap-s2-20261209`；名稱依本次任務指定，不把名稱中的日期當查證日期。

GitHub 發布使用同樹的提交鏈，與本地實跑 SHA 的完整對照見 [PUBLICATION](../../tests/r03_beam_wrap/evidence/PUBLICATION.md)；原始證據不改寫 SHA。

**本片交付獨立幾何 oracle 前置與條文缺口，不是完整的側封／樑下面骨架。** 13 個手算案例能唯一算出的樑與明設面幾何已逐值驗證；每支骨架的位置、長度及承接仍未交付。沒有新產品原生生成器或 App 入口，不能確認包樑，也不能宣稱確認後在一般畫面可見、可選、可讀尺寸與來源。

依本次任務及現行條文，尚未能推導確定的行為保留為缺項，並非把現行 `/7` 的程式限制當成公理禁令。完整明選的獨立垂直面已有合法的一般原生表示；不能僅由房間及樑尺寸猜出整組包樑。

## 交付索引與層級

| 任務 | 本片結果 | 層級／限制 |
|---|---|---|
| 查 R03、W7／#511、main、H2 | 已核實 commit、合併祖先、程式接受域、留言與 CI 首錯；更正三處舊狀態 | W7 是 L3；本輪沒有 W7 的新 L4 驗收 |
| §十、D51a–c、I19 與相關條文 | [逐條表、已核可五行、新提案全文及未套用 diff](R03-BEAM-WRAP-S2-CLAUSES.md) | 已採納條文與新提案分開；沒有改公理 |
| 獨立 oracle | [程式、完整輸入、13 案手算、7 tests](../../tests/r03_beam_wrap/README.md) | 只算可定幾何；不是使用者要求的完整逐支 oracle |
| 原生核心 T→P | 未新增側封／樑底產品；實跑既有 W7 15 tests、既有 oracle 10 tests、垂直面 2 tests，另做 5 個現況探測 | 既有功能回歸不是新產品 P；未把既有 scope 拒絕算成新產品紅測試 |
| App T→P、一般畫面驗收 | 未實作／未驗 | 不是 L4；沒有用 CLI 或預覽表代替一般 App |
| 排除交叉樑、斜樑、柱孔樑組合 | [各自缺少的條文表](R03-BEAM-WRAP-S2-CLAUSES.md#排除範圍各需要什麼) | 未放寬接受域 |
| 指定分支及前置 | 直接疊於 #567 head；PR 應以 #567 分支為 base | 本包研究／設計 PR 不表示側封產品到 L2；產品仍未交付 |

需求帳保留 R03 整套未達 L4／L5，以及 #444／#449 的一般畫面與來源缺口，沒有因本片研究工具把它們消帳。

## 1. 固定基底與前置

| 項目 | 固定 SHA／狀態 | 與本片的關係 |
|---|---|---|
| main | `16f64b652bf9100c8db1d563dbba5b1c7f42a459` | 現行已合併基準 |
| [#511](https://github.com/ZhiQiYang/geometry-axiom/pull/511) | head `9aa40842afdb9655d9fa098d661a41dea1d4b587`；merge `f0db40a39a3b2feef8ec679f96e608cb0f1936de`，台北 2026-12-01 01:41 | 已合併；GitHub compare 與本地 ancestry 均確認為 main 祖先 |
| [#566](https://github.com/ZhiQiYang/geometry-axiom/pull/566) | head `f595a341068fb7a316753a4bba9e57d1dfb9bc22`；open、draft，base main | H2 01–04，各 L2 |
| [#567](https://github.com/ZhiQiYang/geometry-axiom/pull/567) | head `754d880a890d8628d88628e0e416b58ee1d97998`；open、draft，base #566 | H2 05–06，各 L2；本包直接 git 前置 |
| [#540](https://github.com/ZhiQiYang/geometry-axiom/pull/540) | head `b3b21eb8216b717e6723cc310628b4047021bafe`；open、draft，base main | 已核可包樑五行的條文採入前置；尚不在 H2 鏈 |

本包 PR base 是 `codex/h2-05-06-intake-20261208`。開始時讀全部 88 張 open PR，未見另一張以 #567 分支為 base 的既有後續；#566 的 14 則及 #567 的 26 則留言亦已讀取。推送前須再驗 base head，不能只依這份快照。

### 兩項必須更正的舊狀態

1. R03 需求帳原把 #511 寫成 draft／L2／未合併；實況是有限 W7 已 L3。此次原生回歸不補作 App L4。
2. [2026-11-29 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7252538302)是歷史狀態。[J8 第 6 項](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7324188112)已在 12-02 核可包樑五行全文，#540 head 正規化 LF1105–1109 已有它。方向、逐角明選與 B 快速選項不重問；「尚未合併」不是「尚未核可」。

## 2. 已涵蓋到哪裡

[W7 設計](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7243393713)、[T／P 交付索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7243597338)、[#511 後續核對](https://github.com/ZhiQiYang/geometry-axiom/pull/511#issuecomment-7276641421)與[最終遷移](https://github.com/ZhiQiYang/geometry-axiom/pull/511#issuecomment-7277361547)可回查原件。

現行 `flat-ceiling/7` 消費一支正式 D14 單直通樑及明設的水平完成面。它可處理板、木兩層都不碰樑的 clear，或兩層同被樑切成兩個完整矩形分量的 split；按分量重建沿邊材及主副支。它不自動降完成面、不自動移板縫、不生成側封與樑下面。只穿一層、貼牆、未貫穿、多樑及混合孔柱均仍有範圍拒絕。

main 與 H2 尾的 `flat_ceiling_beam.h` blob 同為 `888e2fc0130250706c63f2e502e12aecb98213c6`，既有原生測試 blob 同為 `c19eb84d19cc0737958a80550a6eacf3ae8039cf`。`/7` policy 為 `927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15`，仍明列 `no-auto-wrap`。H2 尾 bridge LF453 仍要求水平 +Z，LF468–470 仍要求貫穿且橫向兩邊都位於 F 內部。

未選 RC 不加入 D41 障礙，但真實未選 RC 穿進本次材料層時，現行有限模板會以 `BEAM_UNSELECTED_RC` 拒絕。不能沿用 W7 初稿「未選者不導致拒絕」覆蓋後續已修行為。

| H2 片 | 實際有限範圍 | 未增加的包樑能力 |
|---|---|---|
| 01 | 完整 generator id/version/policy 分派 | 不產生新包樑版本 |
| 02 | 矩形／單凹角 L | 不決定側封轉角 |
| 03 | 無孔、無柱樑矩形 R-butt | 不適用側封與樑底 |
| 04 | 水平 +N、0/1 普通矩形孔、無柱樑 | 不適用混合 RC 樑 |
| 05 | C1 單內柱，固定 w=min_piece=27，R13 相依與附件原序 | 不提供柱孔樑組合 |
| 06 | `/1`、`/2` 新建矩形多面整批 | 不等於多面包樑或既有五房更新 |

## 3. 為何不能由房間與樑直接交出每支料

依 D14 可算樑盒，依 D41／R41 可算**已明設面**的各層幾何。它們不唯一決定完成面標高、側封範圍、底面寬度、角材朝向或轉角支承。

| 類型 | 本次缺項 | 處理 |
|---|---|---|
| 明選工程輸入 | 各面 F、O/U/V/N、s、板材版本／t、A/B/h、起鋪點、板長軸、gap/X、主支軸 | 需要完整輸入；不是每一個缺值都要新公理 |
| 同宿主真實來源 | 每個必需端部的合法擋面、FIXED/FREE 與 RC 材料語意 | 先按現行 D7/D11/R6 求值；不能把 FIXED 自動說成 RC |
| 已核可但未採入 | #540 包樑五行 | 承接既有採納鏈，不重新要求核可，不在本包擅改公理 |
| 新的組合契約 | 逐角選法對實際板端／板面的約束、完整覆面、有限跨宿主正體積干涉檢查 | [W-BW1–5 全文](R03-BEAM-WRAP-S2-CLAUSES.md#最小必要附加草稿全文w-bw未核可未採入)另附，標「需使用者拍板」，尚未實作 |
| 仍未確認的構型 | 真實側封如無合法端擋，是否可用現行明選同宿主支承構型解決 | 未確認；不寫成不可能。若改採直接固定 RC 背面且自由端，須另有完整建立契約 |

W-BW 是候選的檢查契約，**核可它也不會自動補出側封施工構型或逐支清單**。若已有合法且明設的端擋與有限排法，沿既有 D7/R45 實作是工程工作；只有引入新的端部豁免、跨宿主共材或自動收邊規則時才需要相應新條文。

### 窄樑的反例：樑寬不等於明選底面寬

取料寬 A=27、板厚 t=6、木層 h=33、樑寬 W=26。明設底面寬 D=26 時，這片矩形容不下 27 寬的完整料帶。相同 RC 樑也可以搭配另一份明設 D=104 的設計；`104=26+2×(6+33)` 是該案手填的幾何見證，不是工具自動外擴。後案只通過料帶寬度必要條件，仍不能證明骨架、端部或轉角成立。

I19 狹窄 RC 例外只限特定 boundary 固定段覆蓋端點且仍有真木接觸，不放寬 primary／secondary／custom，也不因整樑 W<A 就成立。不能把 26 mm 樑一律放行或一律判無解。

## 4. 獨立 oracle 與 13 案手算

獨立工具只用 Python 標準庫 `json`／`sys`，不呼叫產品核心、舊 oracle、native library 或 bridge。完整數值與推導在 [oracle README](../../tests/r03_beam_wrap/README.md)；完整輸入及手寫 expected 在 [cases.json](../../tests/r03_beam_wrap/cases.json)。

| 案 | 可定的手算結果 |
|---|---|
| 房中 x 樑 | c1500、W100 → y1450..1550；top2700−depth300=底2400 |
| 貼房間側界 | c50、W100 → 0..100，橫向間隙0；不由接觸猜牆材料 |
| 離側界1 mm | c51 → 1..101；不能吸附成貼牆 |
| 奇寬101 | 負側50、正側51 → 1450..1551 |
| W26、明設底面26 | 樑1487..1513；26<27，只得到料帶必要條件不成立 |
| 相同W26、明設底面104 | 底面1448..1552；樑投影v39..65；104≥27仍非完整骨架 |
| W27、明設底面27 | 樑1487..1514；剛好一個27寬帶不代表四邊排法可行 |
| y樑／負座標 | y−200..1600；x中線−100、W101 → −150..−49 |
| 水平木層侵入1 mm | C2362+t6+h33=2401，相對樑底2400正侵入1 |
| 垂直側封相切 | U+x、V+z、N−y、s−1 → n+y、q39..139；板背V−z |
| 垂直側封侵入1 mm | 面原點y加1 → q38..138，木層侵入樑1 mm |
| 平面只共邊 | 即使q重疊，u/v零面積接觸不構成正體積 |
| 平面分離 | 即使q重疊，u/v分離不相交 |

輸出固定 `status=underdetermined`、`members=null`、`support_relations=null`、`complete_wrap=false`、`product_authorized=false`、`native_validated=false`。這些不是零支成功。`board_back_bounds` 明示為未裁切 F 的座標映射，不是有效 G；輸入比較盒不會自動取得 D41 typed obstacle 引用。

### T→O 與具名撤回

- T：`a887644a3019b09875047b533a67a8578f2856bc` 先加入手寫案例、原斷言及官方 CLI 產生的待 census 套件宣告。oracle 不在時 7 個測試均在 `S2_ORACLE_ENTRY` 真 AssertionError 失敗，0 errors。
- O：`78b67e78c4792a21e4c2d6144e69bbffbb65d8b2` 加入獨立計算器，原 7 tests 通過，未改 T 的 expected／斷言。
- 五項具名撤回在隔離副本執行，原 T 測試不變，每項基線／撤回／恢復都是 exit **0／1／0**；不是 import、語法或編譯錯誤。

| 撤回 | 指定失敗斷言 |
|---|---|
| `S2_ODD_WIDTH_POSITIVE` | `S2_HAND_GEOMETRY_EVERY_VALUE` |
| `S2_OPEN_INTERVAL_CONTACT` | `S2_HAND_GEOMETRY_EVERY_VALUE` |
| `S2_STRUCTURE_NORMAL` | `S2_HAND_GEOMETRY_EVERY_VALUE` |
| `S2_SELECTED_FACE_WIDTH` | `S2_WIDER_SELECTED_FACE_ONLY_NECESSARY` |
| `S2_UNKNOWN_NOT_ZERO` | `S2_UNKNOWN_MEMBERS_NOT_ZERO` |

這裡以 **T→O** 區別研究 oracle 與使用者要求的產品 T→P。它沒有取代原生／App 紅綠，也沒有修改正式突變帳本。另一位審查員逐值核過 13 案，並獨立補 11 組合法及 37 組非法輸入探測；原件與重跑方式見 evidence。

## 5. 本輪原生實跑：證明現況，也保留正例

以原 `tests/binaries.py` 建置 fresh bridge；只把輸出放在本任務獨立暫存目錄，沒有使用既有 stale binary。執行檔 SHA-256：`72aec666742e031d433bcf82351305ae4b307a2abfa9aff71e11277ebb837554`。來源閉包及編譯參數保存在原 fingerprint sidecar。

| 檢查 | 實際結果 | 能證明的範圍 |
|---|---|---|
| `test_r03_beam_native.py` | 15/15，0 skip | 既有 `/7` 原生契約回歸 |
| `test_r03_beam_oracle.py` | 10/10 | 既有 W7 oracle 回歸；不是新 S2 oracle |
| R43 垂直／負側真足跡及 R41 垂直法向兩個既有 tests | 2/2 | 一般原生可以表示完整明選垂直面；不證明整組包樑 |
| 新獨立幾何 oracle | 7/7 | 13 案逐值及拒絕界線 |
| 新 oracle 具名撤回 | 5 組0/1/0 | 五項計算／結果語意義務有測試抓到 |

另以公開 bridge request 做五個具體探測，各保留完整 request/reply、取消結果與 before/after 狀態指紋：

| 探測 | 實際原生結果 | 寫入 |
|---|---|---|
| 明設整間低面 C=2361 | clear、有53支；預覽後取消 | 零 |
| 垂直側封 | `UNSUPPORTED_SCOPE`，現行模板只收水平 | 零，無部分預覽 |
| 貼牆樑 c50/W100 | `BEAM_SCOPE` | 零，無部分預覽 |
| 只取樑投影的底面矩形 | `BEAM_SCOPE` | 零，無部分預覽 |
| W26樑＋明設整間低面 | clear、有53支；預覽後取消 | 零 |

兩個53支正例都是**整間低水平面**，不是側封或單獨樑下面。垂直面的兩項一般原生正例則使用自己的正式明設來源，不繞過 `/7` 守門。

原始紀錄、fingerprint、來源 SHA 與重跑命令見 [evidence](../../tests/r03_beam_wrap/evidence/README.md)。沒有二次編輯 stdout 來製造綠燈，沒有提交執行檔。

## 6. 正式 CI 與未驗項目

本地 `run_all.check_registry()` 的實際首錯是 `R386_NATIVE_EXACT_EXPECTED: node:framing_openings_session`；`allow_pending=True` 的宣告形狀檢查回 `[]`，後者**不等於正式通過**。本片新 unittest 仍由官方 `--init-suite` 登記為 `pending-ci-census`，沒有手填計數／成本。正式計數與成本須從 `Native suite measurement` 原 artifact 採入。

開工時 #566／#567 各22 checks完成、9成功／13失敗；已讀原始日誌首錯：

| 前置 | registry | native／freshness | canvas |
|---|---|---|---|
| #566 run `48007334350` | `R386_NATIVE_EXACT_EXPECTED: node:framing_openings_session` | `EVIDENCE_RECORDS_REFUSED`，149 stale、3 retired | `R386_CANVAS_COST_RECEIPT_REQUIRED: P2053` |
| #567 run `48009548173` | 同上 | 同上 | **`R386_CANVAS_COST_SOURCE`** |

這些上游首錯不是本片產品的 T 紅燈，也沒有被本片局部綠覆蓋。本包自身 push 後的實際 CI 狀態另記 PR 留言，不以此歷史表代替。

本片沒有驗：完整側封／樑底逐支 oracle、新 native builder、App 正常入口、1400／390一般畫面、選取尺寸與來源、包樑 undo／redo、保存後全新服務＋瀏覽器冷開、Windows、實體手機及 L5 使用者驗收。沒有調低舊測試門檻、改 golden 或以預覽／CLI 當一般畫面完成證據。

## 7. 後續產品片的具體交付門檻

1. **完整 oracle 先行**：取得完整明選來源及至少一個合法同宿主支承構型後，獨立列出每面每支 id／角色、局部與世界位置、全截面、長度、兩端引用及板縫逐段承接；至少六案必須包括貼牆、房中、W<A、相切／侵入與轉角，不以本片13個幾何案抵充。若某項要新固定模式，先補其全文核可，不能硬套 I19 例外。
2. **native T→P**：先把正向逐支期望及錯來源、跨宿主假承接、干涉、容量／過期零寫入釘成具名斷言，再做不可變的新模板版本／policy。維持舊 `/7` 已保存語意；各面一併原生重驗，一次確認，失敗無部分輸出。
3. **App T→P**：沿既有面內入口呈現明選來源與逐角剖面，預覽完整各面，再一次確認。1400／390 真 Chromium 由一般操作驗取消、確認、undo／redo、保存及冷開。UI 新增時一併整併重複控制，不新增第二套面編輯入口。
4. **一般畫面獨立驗收**：確認後、重做後、冷開後，都要看得到每面骨架、點選得到每支、讀到當次長度／截面與正式來源；主畫布、面內及檢查器的實際結果分別記錄。只有預覽表或三視圖有料，不能消掉 #444／#449 的既有缺口。
5. **前置及終審**：#566→#567 的證據與採入鏈、#540 條文採納、新稿核可／採入、正式 census／成本／ME／AE、同 head CI 與獨立審查各自保留。此交付不自評可合併，不合併、不刪分支。

本次需要使用者拍板的只有另附 **W-BW 新增全文**及未來若確有需要的新固定模式；不是重核已批准的 §十或 #540 五行。當下尚未確認的施工構型會繼續標明，不以建議代替決策。
