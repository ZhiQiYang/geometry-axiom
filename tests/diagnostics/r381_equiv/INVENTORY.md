# #381 第三版熱點盤點與本片選擇

**本片選 A1：4／5／17 bytes 的精確短鍵比較。** 開工前的固定 main 與在途 PR 中，未發現第三版
A1 的實作。它可以在保留全部鍵 bytes、來源圖、順序、錯誤與完整重驗語意下單獨交 T → P。
本文件屬 **L1：既採設計，待實作採證**；以下是選片前的靜態盤點，不是效能通過或產品可用收據。

## 固定來源與調查範圍

- 本輪盤點 main：[`16f64b652bf9100c8db1d563dbba5b1c7f42a459`](https://github.com/ZhiQiYang/geometry-axiom/commit/16f64b652bf9100c8db1d563dbba5b1c7f42a459)。
- [#381 第三版依實測熱點設計](https://github.com/ZhiQiYang/geometry-axiom/issues/381#issuecomment-7264334215)：設計基準 main 為 `c788e9cb10592bb9ce7daf6c9f7e2c6a7bd8e728`。
- [#381 設計巡檢](https://github.com/ZhiQiYang/geometry-axiom/issues/381#issuecomment-7324133172)：GitHub UTC 日期為 2026-12-01，留言標示台北 2026-12-02，基準 `43d7e01f98515d894cbd3a539391efcb0cc51e7c`。等價優化可依既有工作續作；圖契約或重驗規則另案處理。
- 原剖析：[`claude/381-profile-20261130 @ de0ab192fb12eceaca048452c172f558b61d873a`](https://github.com/ZhiQiYang/geometry-axiom/tree/de0ab192fb12eceaca048452c172f558b61d873a/tests/diagnostics/r381_profile)。歷史數值只作設計來源，不當成本輪實跑。

本輪已檢視當時 **87 張 open PR 的 changed-file 清單**，再讀相關產品差異；不是宣稱對 87 張
PR 都完成整張獨立審查。其中沒有一張修改 `geometry-core/kernel/source.c` 或 `source.h`。
以下「未做」特指第三版所描述的完整工程片；不代表相關程式從未有過優化，也不代表其他可能
優化已窮盡。結論固定在上述 main／PR 快照，不隨浮動分支名稱自動更新。

## 第三版各片狀態

| 片 | 設計內容 | 開工前 main／在途狀態與判斷依據 |
| --- | --- | --- |
| **A1** | 精確短鍵驗證 | **未做，本片選用。** `source.c::geo_source_ref_equal` 仍是原共同 comparator，沒有 4／5／17 bytes 分支；主體 blob 與第三版基準相同，87 張 open PR 無該檔改動。 |
| A2 | 同 consumer 的有序依賴批次 | **未做。** 原 scalar node／edge／depend-hint 路徑仍在；未見第三版所要求的有序批次 writer、逐項失敗 prefix 與相同插入順序實作。已有 edge 快路徑不等於 A2。 |
| A3 | nodes／短 keys 的 stable blocks；有證據才做 edge chunks | **未做。** `source.c` 的原 node／key 配置及 edge 動態陣列仍在。既有連續 edges 不是新 edge chunks，不能算 A3 已完成。 |
| B1 | 同候選／幾何世代的純 facts、host 資料重用 | **未做第三版 B1。** H facts 與相關 W 主體未變；未見第三版要求的世代、graph incarnation、snapshot mode 失效界線與稀疏 cache。已有 memo 與舊 #323 的每次驗證讀取重用須分開計。 |
| B2 | 原始 face index 重用，每次仍按 exclude／cap 求結果 | **未做。** `contact_world.c`／`contact_sources.c` 未變，未見按穩定 facts 世代與方向共用 raw sorted index 的第三版實作。既有最終結果 memo 不等於此片。 |
| C1 | compact DTO，保留每個原 authority dependency／失敗順序 | **未做。** member-reference、H adapter 與驗證主體未變，仍走原完整 DTO／讀取路徑；未見第三版 compact projection。 |
| C2 | 依 typed placement 分桶，保留原全域順序與同面判式 | **未做。** 既有同面守門與 #394 的每個 outer member 只讀一次 host 已在 main；第三版同面桶尚未做。官方 512 single 本來全在一面，不能宣稱分桶減少該場景 pair 數。 |

第三版撤回的 strip 主片及跨 validator 共用首次 memo，不重新列成待交付的 A／B／C 成果。

## 已合流與仍在途的相關工作

| PR | 固定 commit／head | 與本片的區別 |
| --- | --- | --- |
| [#394](https://github.com/ZhiQiYang/geometry-axiom/pull/394) 已合流 | merge `7c04d0c201eb86871bfe87e96b0c50587b69183d` | 歷史 ring 與 W 驗證的 host-only-once 已是 main 基線；不能再次列為本輪收益。 |
| [#416](https://github.com/ZhiQiYang/geometry-axiom/pull/416) 已合流 | merge `abc348d0a6425796c982a145d50327ac044efd02` | bay 解碼重用，遵循回傳內容逐位元組相同才重用的既採 A 案；不是 A1 鍵比較，也不是新 B1 facts cache。 |
| [#431](https://github.com/ZhiQiYang/geometry-axiom/pull/431) 已合流 | merge `2562aee65c9f21a9ffdfd684100102d764bc2eb4` | JSON ASCII 寫出快路徑已在基線；輸出序列化收益不重算到本片。 |
| [#496](https://github.com/ZhiQiYang/geometry-axiom/pull/496) open／draft | head `58a6744fcf7b4f40d877c65ebb7e1ae5f1ce40f3` | X7-S1 預算與 template marks 批次。`references.inc` 產品差異僅鄰近 deferred-validation 作用域註解；真正批次改動在 `geometry-web/framing_template_bridge.inc`，失敗時還原 World／diagnostics、reset source graph，再依原逐句流程重播。沒有修改 A1 的 K comparator。不能將它的批次重驗收益當成本片每次重驗內部的收益。 |
| [#323](https://github.com/ZhiQiYang/geometry-axiom/pull/323) 舊 open PR | head `4ea6c50796711ed1e79bae89c93d07037d317837` | 早期 per-validation footprint source read 重用，涉及 H reference sources、world validation、references 及 W contact sources。它不是已合流成果，也不是第三版 B1／B2／C1／C2 已完成的證據；不觸及 A1 comparator。 |

其他在途改動即使碰到 `references.inc`／template bridge，也不據檔名重疊推定已完成第三版熱點。
例如 #526／#543 的 guide 容量工作，不能算成 A2 有序依賴批次或 C2 同面桶。

## 固定產品 blob 證據

下列九個檔案在第三版基準 `c788e9cb…` 與本輪 main `16f64b652…` 的 Git blob **逐一相同**。
因此不是僅依留言聲稱「尚未做」。下表記錄完整 Git blob ID，可在相應固定 commit 直接核對。

| 檔案 | 兩個固定 commit 共用的 Git blob |
| --- | --- |
| `geometry-core/kernel/source.c` | `9c263fd246d365af89edd8e54adb34e16f2dc3c8` |
| `geometry-core/references.inc` | `985b2fcb5bfb8a6137f47a295b5dcfd7a6ebdf3a` |
| `geometry-app/native/reference_sources.inc` | `13edabc10a8f205f49a7fdff86d6d668388464ae` |
| `geometry-app/native/world_validation.inc` | `181c0124de7e3f74981d218043f37c620a4c333d` |
| `geometry-templates/woodworking/native/world_validation.c` | `b60d5c7dd5a000520ed78e8beb8305bc4dcd80e0` |
| `geometry-templates/woodworking/native/contact_world.c` | `58627b30080b162025b6986083019f70cbeb3186` |
| `geometry-templates/woodworking/native/contact_sources.c` | `4291a00dee1d97243b5f236085308d3b079cea5f` |
| `geometry-templates/woodworking/native/member_reference.c` | `b981ec935b88be01940b70992db5f055ffc2130f` |
| `geometry-templates/woodworking/native/assembly_sources.c` | `eeeb4020078c4770ec4e00ff3f51acfe327df983` |

87 張 open PR 快照編號：570、569、568、567、566、565、564、563、562、561、560、559、558、557、
556、555、554、553、552、551、549、547、546、545、544、543、542、541、540、539、538、531、528、527、
526、525、524、522、520、518、517、516、515、514、513、510、503、502、500、499、498、496、493、491、
490、489、488、486、485、484、483、482、481、480、479、478、477、474、473、472、471、470、469、468、
466、464、463、460、459、457、388、387、331、325、323、213、194。

## 本片交付邊界

A1 保留 provider／key size／非零 key 指標守門，完整比較短鍵每一 byte；其他長度仍走原路徑。
不引入新公理、不改公開來源圖或列舉順序、不改重驗規則，不以 hash、pointer 或 ordinal 取代完整
鍵身分。這是沿已採設計實作，沒有新的產品拍板題。

T → P 必須另交逐位元組差分與具名效能預算測試。第三版 A1 的既定假說為
`13.5% × 40% = 5.4%`：同機至少三組成對 user CPU 改善、方向一致，median 達固定門檻；
保留 111／512 原值、sys／RSS 與尾段資料，不放寬原時限、斷言、golden 或 pin。具體量測流程見
[README.md](README.md)。本盤點沒有執行 CPU 測試或 benchmark，未證明收益，亦不宣稱 #496 X7 預算已通過。
