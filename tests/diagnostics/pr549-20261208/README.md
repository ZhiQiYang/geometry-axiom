# 【ChatGPT 實作】#549 合流分支交付與剩餘阻擋（2026-12-08）

**目前 L2，待審查與驗收；本實作方不自批可合併。** 本包處理 549-15、549-16、兩處未納入原因顯示，以及撤回測試的一般 Error／具名斷言區別。549-34 仍未結案；正式 registry／成本量測、ME／AE 與真瀏覽器證據仍有缺口。

## L0–L5 與授權範圍

| 層級 | 本包狀態與證據 |
|---|---|
| L0 已記下 | 接續 [原合流 bundle](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7500482514)、[合流審查](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7500490159) 與使用者本次修復指示。 |
| L1 規格已拍板 | 僅依既有公理推導修復；`公理層.md` 未修改。IO 09–15 等 I78 全文核可，不動其行為。 |
| L2 已有實作、待審查 | 結果交回 [PR #549](https://github.com/ZhiQiYang/geometry-axiom/pull/549)；另以本包分支建立 draft PR 取得自然 CI。README 建立當下尚待新 draft PR 自然觸發，CI 讀回結果另貼 PR。 |
| L3 進 main | 未到；本輪不合併。 |
| L4 App 實際可用 | 未查證；Node 測試及 VM 不構成真瀏覽器操作驗收。 |
| L5 使用者驗收 | 未查證。 |

使用者本次只授權推送 `codex/pr549-i63-merge-20261208`。原 #549 head `991c76b2cdeccf0b0f53da7e7d4cf3043ad98311` 與 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 均不動；不合併、不刪分支。

## 來源、commit 與證據定位

GitHub connector 無法保留原 bundle commit 的完整原始 metadata，因此重建的是等 tree／對應 parent 的提交；**沒有保留原 commit SHA**。請勿把下表當成原 SHA 已直接上傳。

| 節點 | commit | tree／parent 關係 |
|---|---|---|
| 原 bundle 合流 | `4bd3c195606b441af0a472ba7e18045a3ae4a905` | tree `7efff5b90e4496491936f4cde1a60b45c329fe27` |
| 遠端重建合流 | `9eff6e17d05e730b7f8fb829c4b1bfceade4aad8` | 同上 tree；同原合流 parents：`f18683d99c01543da66bc63220eb6469f7dc647f`、`972a9675deef2a8eda12f9626878e45646cfd606` |
| 原 bundle 具名紅測試 | `357a5653a315b809df1659e79ee3adafcbe43396` | tree `01b6f6685d97ad254be747555d6f1934a9c2278e` |
| 遠端重建測試 | `79868a74d03e6870c7033d0593f7b1ba77e86050` | 同上 tree；parent 改接重建合流 `9eff6e17…` |
| 本輪 T（先紅測試） | `ec91be91ebca8f547e79dbbfc5f16b4e61910688` | tree `c5f9faf2f48675b5842e297cfefff2da5f3a73ce`；parent `79868a74…` |
| 本輪 P（行為修正） | `98f8aabd30a03d67716c63cda9395659b76ff234` | tree `8ec872344700a2ca906461b33bd29b3943738392`；parent `ec91be91…` |

`公理層.md` 引用前已將 CRLF 正規化為 LF；LF SHA-256：`480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd`。行號以下均依此 LF 版本，不以切片文件取代公理。

本目錄 [raw-evidence.tar.xz](raw-evidence.tar.xz) 為完整原始輸出：207,884 bytes，SHA-256 `dd3610565a15da82866ff4619e8dcdb22100a870cbeb380f4643a3ae48781693`。內有 945 檔（含 `pr549-evidence/MANIFEST.json`）；其餘檔案展開共 8,410,103 bytes。各命令、exit、stdout、stderr、variant 與來源雜湊均保留；不是只有摘要或截圖。

**執行來源限制：** 最終 raw 在 `79868a74…` 工作樹套用並凍結六檔後親跑，當時 T／P 遠端 commit 尚不存在。事後以 `git show 98f8aabd:<path>` 對照六檔及八套測試 command 的 input hash 全部相同；對照記錄在 archive 的 `source-verification.json`。這是實跑來源與 P bytes 相符的證據，不宣稱當時已在 P head 上執行。A32 的 `head` 如實保留 `79868a74…`。

## 549-15／549-16：條文、改動與先紅後綠

條文依據：D51a（992–1000 行）允許保留尚不能解析的原始觀察；D51b（1004–1008）分開未納入原因、實際供值與已定子集；D51c（1016–1020）要求精確值及同基準三值矛盾；R58b（2819–2827，尤其 2823、2825）以已確認底／高及可選牆厚供值，子集須明確承認；I63c（1949–1963）要求核對範圍及逐欄狀態可重算。

本輪行為與測試共六檔：

| 檔案 | 修正用途 |
|---|---|
| `geometry-web/reconstruction-data.js` | 非法但未採用的觀察保留並列 `invalid-value`；未確認牆厚列 `needs-review`，不代填；reader／writer 共用 omitted 分類。 |
| `geometry-web/reconstruction-workspace.js` | 保存模型摘要顯示非法值與需複核的不同原因。 |
| `geometry-web/space-workspace.js` | 明確子集入口顯示相同原因，保留使用者明選子集流程。 |
| `tests/test_r13_reconstruction.js` | 重現兩項阻擋、讀寫一致、採用／偽造拒絕、有效三值矛盾仍拒。 |
| `tests/test_r13_reconstruction_ui.js` | 摘要原因可見的具名斷言。 |
| `tests/test_r13_space_entry.js` | 子集入口原因可見、實際供值與模型核對保存。 |

`relationCheck` 只把未採用觀察的 decimal／unit／integer-mm／domain 解析失敗視為不能參與比較；`K.solve` 在 catch 外，有效且同基準的三值矛盾仍拋出。直接確認、實際採用及偽造確認仍先通過完整 record 驗證；RC 供值仍要求其確認條件。沒有把非法值轉成正式幾何。

三條舊測試預期同步改義，明列以便審查，並非把原失敗隱藏：

1. `R13_E1_INVALID_TOP_BLOCKED`：由未採用非法 top 一律阻擋，改為保留原文、列非法未納入並允許合法已定子集；偽造／採用非法 top 仍拒。
2. `R13_THICKNESS_NEEDS_CONFIRMATION`：由未確認可選 wall 一律阻擋，改為 `wall=null`、列需複核且要求子集明選；真確認後才供值。
3. `R13_I63C_RELATED_SUPPLY_UNREADABLE_BLOCKED`：由相關列只要有未採用非法文字便阻擋，改為依實際供值判斷；非法觀察必列 `invalid-value`，偽稱 `needs-review` 仍拒。

| 項目 | 修正前具名紅 | 修正後 | 撤回／還原 |
|---|---|---|---|
| 549-15 非法未採用 top | `R13_549_15_INVALID_TOP_DEFINED_SUBSET`，exit 1 | exit 0 | 0／1／0 |
| 549-16 未確認可選 wall | `R13_549_16_PENDING_WALL_DEFINED_SUBSET`，exit 1 | exit 0 | 0／1／0 |
| 摘要非法原因顯示 | `R13_549_15_INVALID_TOP_REASON_VISIBLE`，exit 1 | exit 0 | 0／1／0 |
| 子集入口原因顯示 | `R13_549_PENDING_ENTRY_REASON_VISIBLE`，exit 1 | exit 0 | 0／1／0 |

原始位置：執行目錄 `evidence/subset/`；archive 對應 `pr549-evidence/subset/` 下 `red-549-15`、`red-549-16`、`red-summary-label`、`red-entry-label`、`green-data`、`green-ui-entry`，以及四組 `*-baseline`／`*-withdrawn`／`*-restored`。`withdrawals-report.json` 保存各具名 marker、來源與 variant hash。每次撤回只在暫存 variant 生效，還原後確認綠；未把撤回版寫進產品。

## 原 32 項撤回與原八套回歸

依 [A32 審查](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7507320878) 重建撤回 driver；原先審查 driver bytes 未提供，因此不能宣稱與原 driver 逐 byte 相同。重建 variant、命令、來源 hash、錯誤型別及完整 raw 隨包保留，可逐項重新審查。

| 核對階段 | 親跑結果 | archive 位置 |
|---|---|---|
| 歷史測試重現 | 11／11 先拋一般 `Error`，屬 `non-assertion-red`，不是具名斷言命中 | `a32/historical-errors/` |
| 還原 bundle 測試 | 32／32 `named-kill`，各 0／1／0 | `a32/bundle-restored/` |
| 本輪六檔凍結後 | 32／32 `named-kill`，各 0／1／0 | `a32/final/` |

原 bundle 的三處非同步成功路徑使用 `assert.doesNotReject(..., named_marker)` 攔住一般 Error，使撤回命中 `AssertionError`／`ERR_ASSERTION`，保留原本拒絕條件。不能只以 process exit 1 宣稱殺死正確行為。

原八套由本輪實作方親跑，**125／125，fail 0、skip 0，exit 0**：`test_r13_reconstruction.js`、`test_r13_reconstruction_store.js`、`test_r13_reconstruction_ui.js`、`test_r13_space_entry.js`、`test_r13_rc_data.js`、`test_r13_rc_geometry.js`、`test_r13_rc_store.js`、`test_r13_rc_ui.js`。原始輸出在執行目錄 `evidence/subset/all-eight-final/`，archive 對應 `pr549-evidence/subset/all-eight-final/`。

## 其他親查與限制

| 檢查 | 實際結果與範圍 |
|---|---|
| 語法 | 六檔加完整 `app.js` 共七檔，`node --check` 及 `new Function` 均 exit 0；raw `subset/syntax/`。 |
| 嚴格 native registry | exit 1，原文 `R386_NATIVE_EXACT_EXPECTED: node:h6_cold_open`；raw `subset/registry/`。不能把原八套綠當成 registry 通過。 |
| Canvas registry | exit 1，原文 `R386_CANVAS_COST_RECEIPT_REQUIRED: P5356`；raw `subset/canvas-registry/`。 |
| Architecture scanner CLI | exit 0、`diagnostics: []`；raw `subset/architecture-scan/`。這不是 fresh AE 採入證據。 |
| 原 r355 Node VM harness | exit 1，未載入 `touch-gestures`，`CanvasTouchGestures.attach` 無法取得；raw `subset/app-vm/` 原樣保留。 |
| 補齊真前置的 scratch VM harness | 載入產品實際 `touch-gestures` 後，完整 `app.js` 執行至初始化結尾，exit 0；原 assertions 未移除，未知 global 負控制仍在；raw `subset/app-vm-real-prerequisite/`。 |
| 真瀏覽器／非同步啟動 | 未查證。VM 的 DOM／browser shims 不證明實際 UI、網路啟動、觸控、冷開或 L4。 |
| 實作內部只讀檢查 | 對六檔 diff 未發現新的阻擋：非法未採用觀察可留、採用／偽造仍拒，有效三值矛盾不被 catch 吞掉，reader／writer 分類一致，兩 UI 區分原因；僅屬內部檢查。 |

## 549-34 未結案：四條路徑及缺少的證據

接續 [原 coverage 審查](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7436846845) 及 [B 摘要審查](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7507382853)。公理 D63（1183–1185、1198–1199）、D65（1211）、I76(c)（2110）、I77（2117–2121）、R62（2875–2878）要求完整明選輸入、同一快照重算、必要輸出及保存見證。切片文件寫暫不支援，不能授權遺漏使用者明選障礙。

| 路徑 | 目前親查缺口 |
|---|---|
| JS carrier reader | `geometry-web/model-carrier-store.js:33` 拒絕非空 `input.obstacles`；來源對應仍以 uses 為主。 |
| Python carrier reader | `geometry-web/model_carrier_store.py:123–125` 仍拒絕非空 obstacles。 |
| D1 來源重關聯 | `geometry-web/source_reassociation.py:234–240` 在 native candidate 前以 `REASSOCIATION_SCOPE` 拒絕障礙。 |
| carrier edit | `geometry-web/model_carrier_edit.py:231–236` 重建輸入固定 `obstacles: []`；`_fixed_sources` 亦僅驗 uses／空障礙。只刪 reader guard 仍可能提前拒絕或丟失障礙。 |

既有 `model_update.py:178–195` 接受 typed column／beam 障礙、488 行保留明選障礙，因此不能用 faces 本來無障礙解釋這項缺口。本輪未擴大修改上述載體實作，也未親跑障礙完整端到端流程。

結案尚缺：合法障礙明選清單進入同一快照的 JS／Python／native candidate 與正式記錄；完整來源 identity、witness、replay；失敗保留舊完整模型；含障礙 ZIP 冷開與巢狀 scenario；舊版格式不偷升級；undo／redo 及真 UI。以上均須附具名先紅後綠／撤回證據與操作證據。目前維持阻擋，不宣稱 549-34 已修好。

## 需要維護方

### 正式 native／Canvas 量測與登錄

已親讀 `.github/workflows/integration-tests.yml`：`pull_request` 無 draft／分支過濾，`push` 只限 main。故推新 codex 分支本身不會觸發這份 workflow；以 main 為 base、新分支為 head 開 draft PR 後自然觸發，再讀回結果。PR job 的 checkout 可能為 merge ref，回報須分別列 head 與實際 execution SHA。README 當下尚無本輪新 draft PR CI 結果；不得沿用 #549 舊 head 綠燈。

25 個新增 native suite 缺正式成本：下列 23 個仍為 `pending-ci-census`，另外兩個 script 為 `exit-code-only` 但仍缺成本：

```text
node:h6_cold_open
node:h6_project_compat
node:project_save_compat
node:r13_rc_data
node:r13_rc_geometry
node:r13_rc_store
node:r13_rc_ui
node:r13_reconstruction
node:r13_reconstruction_store
node:r13_reconstruction_ui
node:r13_space_entry
node:test_r09b_carrier_store
node:write-safety
node:y8_r13_placement_handoff
py:test_atomic_output_contract
py:test_dump_io_contract
py:test_host_write_contract
py:test_model_output_contract
py:test_r09b_carrier_store
py:test_r09b_model_carrier_edit
py:test_r09b_source_reassociation
py:test_scenario_cleanup_contract
py:test_y7_io_failures
script:r09b_model_carrier_oracle
script:r09b_source_oracle
```

需在這條分支 dispatch `native-suite-measure.yml`，每次 `suite=精確 ID`，取 `native-suite-measurement` artifact 的 `report.json`，用 `tests/native_registry.py --import-suite <ID> --run-id <RUN> --job-id <JOB> --artifact-id <ART> --member report.json --planning-upper-ms <UPPER> --out <空外部暫存目錄>` 正式採入。`UPPER` 必須大於實測且小於 1,200,000 ms；不手填 measured 或猜 expected。依 `tests/FRAGMENTED-REGISTRIES.md` 回填原始 receipt，跑 registry trusted-main／selftest、各原 suite 及完整驗證。列出 IO 相關 suite 僅為現況盤點，不授權改 IO 09–15 行為。

Canvas `P5356` 仍缺成本，需 dispatch `canvas-section-measure.yml`、`section=P5356`，取 `canvas-section-P5356` 原始 ZIP，以 `node geometry-web/canvas_registry.js import-cost --id P5356 --artifact-id <ID> --artifact <原始.zip>` 採入並跑 registry／Canvas 原套件。不得手填 0。P4313／P4314／P4635 有 receipt 記錄，本輪未重新驗證其官方 ZIP 適用性，勿宣稱全部 Canvas 成本已驗證。

### ME／AE、障礙路徑與最終審查

本次工具未提供 workflow dispatch；上述正式量測及下列 ME／AE 手動啟動列為需要維護方。尚未替維護方啟動或採入，不能說已排程。

- `mutation-evidence.yml` 的 PR paths 未涵蓋這批產品變動，新的 draft PR 不保證自動重生 ME。需對本分支 dispatch 完整 ME，保留 `mutation-shard-*`、`mutation-complete-evidence` 與 `architecture-repo-evidence` 原件；完整 ME 已包含 AE，不必重複另跑。
- ME 採入用 `.github/scripts/evidence_records.py adopt --root . --artifact <DIR>`，再 `check`、`materialize` 與 `tests/mutate.py --check`；提交 `.github/evidence/mutations` 的正式記錄，不提交 materialize 的 seed `tests/mutants_results.json`，不改造 execution head／hash 冒充 fresh。
- 若只缺 AE，dispatch `architecture-evidence.yml`，從新 execution 的 `architecture-repo-evidence` 採入完整 key／raw 到 `.github/evidence/architecture`，跑 `.github/scripts/evidence_architecture.py check --root .`。CLI scanner 綠燈及舊 raw 重貼均不能替代 fresh AE。
- 549-34 需維護方承接上述四路徑實作與完整端到端證據；本包僅明確定位缺口。IO 09–15 仍待使用者 I78 核可，不動。
- 真瀏覽器操作與 L4、L5 未查證；正式 CI 全綠也不能代替使用者驗收。

**本包與新 draft PR 的最終 head、原始證據及 CI 讀回結果，交雲端 Claude 獨立終審。實作方維持 L2，不自行宣告可合併。**
