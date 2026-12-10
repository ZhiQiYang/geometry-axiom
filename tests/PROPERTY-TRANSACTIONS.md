# Y7／Z5-S2：候選交易、歷史與 R03 差分

## H4 仲裁列車的正式遷移

本片從 #522 `b5b30c9fb129a2599aa659852fa643d79f0225b2` 取交易測具，
從 #500 `c42e55fd042a9e7b392b556fa05a2a217cafe62b` 取未改的 driver／package；
基底為 #533 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`。
承接 #516 T9（留言 7277188795）的裁判狀態遷移，另按 Y3 政策表補上 incoming family 檢查。
沒有修改公理、RNG、固定 seed、oracle 原件／pin、既有 assertion 或任何 timeout。

Y3 規則 5 保留；取消義務的狀態明列為 `live / replacement / terminal`：

- 排他 owner 未到精確確認、取消或經編輯鎖授權的 orphan recovery 前，取消義務持續存在。
- soft owner 只有被**成功接受的 soft preview**替換，才退休舊取消能力；新的 token 必須不同。
- preview 被拒絕，不改原 owner 義務。exclusive preview 不得接替仍在 native 槽內的 soft owner。
- replacement 保持 World／有效 history／revision／identity-session 零寫入，舊 token 不得取消新候選。
- `Y7_OWNER_CANCEL_REACHABLE` 未刪除，只對仍為 live 的原 owner 執行；非法替換另紅在
  `Y7_SOFT_REPLACEMENT_POLICY`，不可靠把 owner 從 live 集合移除而自我判綠。

新增純裁判控制明示是模擬回覆，不計入 native 或 2,000 搜尋案。真 native 固定回歸增加原
7101:67（R02 → engineering → 舊 R02 cancel）及 7101:28（R03 遭後來預覽競爭）。
原長搜保持 seeds 7101／7102／7103／7104，各 500 案，必須全部完成再報總通過數。
未跑、infrastructure、未完成搜索不得當通過；Chromium 未在本片執行。

H4 只納入四個與候選交易相關的 suite；#522 的 I/O-failure suite 留給 #524／H6，不重複新增。
這份測試切片不代表 #500 或 #522 已整張合併，兩張不列 H4 關閉清單。
正式 census／cost／Mutation／Architecture 均待套用端以最終來源量測與採入。
下列「原交付」敘述保留歷史來源與邊界，不能充當 H4 本輪執行證據。

## 原交付來源

任務：[issue #495 工作包 Y7](https://github.com/ZhiQiYang/geometry-axiom/issues/495)。
交付位置：issue #386。本片只新增測試，不修改產品、公理層、舊 suite 或既有時限。

## 基底與套用

開工 main：`8d1134c2219964f151e51df096c4914fe7e7c79b`。

1. 在該 main 套用 [Z5-S1 T 原件](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7239483249)。140,074 bytes，SHA-256 `bc16d783ab4f3d47654152f6547b1c3508fb1f240ba140cf7c19a6680fb556b3`。
2. 套用本 Y7 T。S1 的 12 個檔案逐 byte 保留；本片使用它的有界真 bridge driver。
3. 原 Z2 oracle 的執行依賴已以唯讀離線來源包附在 `tests/property_y7_vendor/`，不用額外套入 Z2 的 suite 或產品檔，也不需要網路。
4. 產品仲裁修正屬 #495 Y3；I/O 假成功另需產品修正。本片保留具名紅，不提供空 P，不把未修缺陷標成 expectedFailure。

Z2 來源：[issue #205，comment 7239751136](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7239751136)，原順序 T → P，並恢復其固定 Policy A／legacy 來源。附包只包含原 bytes；解碼後 archive 93,100 bytes，SHA-256 `5cbd745d88014ccd45d6616c8e62495288b1cd7f6accf6a82130a5a0c3a88ea0`。原件缺失、來源改變、解碼或 import 失敗是 infrastructure，不能 skip 或當產品紅。

若 S1 driver API、Z2 原件或 main 的 native protocol 被退修，須重新核對 adapter、來源 pin、固定 corpus 與實際輸出，不能沿用舊收據假稱目前來源已通過。未承接任何 #469 App 檔案；其 App 租約仍須在正式合流後另驗。

## 性質與觀察邊界

公理依據為 I8／I8a 的候選原子性、過期拒絕、正式 World 與定義保留；D9／I36／I39／I56 的來源保存。具體交易性質與租約要求來自 Y7 工作包。本片不增加或更改條文。

| 性質 | 真正觀察與裁判 |
|---|---|
| 預覽、取消、拒絕零寫入 | `Y7_*_WORLD_BYTES`、`Y7_*_HISTORY_BYTES`：`memcmp` 完整 live World 與邏輯有效歷史 entry；另核對 revision 與 identity session |
| 身分保留序號（Y522-2） | `Y7_{REJECT,SAVE,CANCEL}_IDENTITY_PENDING`、`Y7_PREVIEW_REJECTED_IDENTITY_PENDING`：無效動作不得改 `g_identity_pending_count`；成功取消且已無候選時 `Y7_CANCEL_IDENTITY_PENDING_DROPPED` 要求歸零。裁判撤回以 `-DY7_JUDGE_MUTANT_PENDING_LEAK` 的 mutant observer 驗證 |
| JS 專案與附件（Y522-2） | `Y7_JS_PROJECT_UNCHANGED`、`Y7_JS_FEATURE_ATTACHMENTS_UNCHANGED`：取消／拒絕／交錯後 ProjectStore 狀態與 featureAttachments 與 baseline 深度相等 |
| 確認一筆歷史 | `Y7_CONFIRM_EXACTLY_ONE_HISTORY`：有效 undo count 恰加一、redo 清空；一筆 undo 的完整 World bytes 與 canonical 定義回復、一筆 redo 完整定義回復 |
| 取消可達 | `Y7_OWNER_CANCEL_REACHABLE`：對 live owner 送出原 family 的公開取消指令，必須收到該 token 的 `cancelled:true`；合法 soft replacement 改驗舊 token 已退休。成功取消／確認後該 native candidate 不再 active |
| 真 JS 租約 | `Y7_R03_LEASE_HAS_REACHABLE_CANCEL`：main 的真 Session、ReferenceWorkspace、EngineeringAdapter 與真 bridge，驗原 Session 能取消並釋放 lease |
| 過期與錯 token | 拒絕後 World／有效歷史 bytes 不變；stale 判據必須先有實際 revision 改變，減例不能刪掉這個前置 |
| 保存與重開 | 保存動作只讀；重開保存當時的原檔，不拿取消後的新 dump 取代；同程序與新程序皆逐 byte 比較 canonical 定義 |
| R03 差分 | 原 Z2 所生成的每支成員、來源、縫、mark、完整三維 geometry、八個頂點；全列 support 的軸、signed k、區間、左右實寬、supported 與 supportComplete；確認後再驗正式 guide 與引用 |
| I/O 拒絕 | `Y7_DUMP_IO_FAILURE_REJECTED`：只降低 bridge child 的 file-size limit，寫出失敗不得假回成功空場景 |

### 原始 bytes 的精確範圍

`tests/y7_transaction_bridge.c` 包含未修改的產品 dispatcher，只額外辨識 stdin 的 `y7-capture`、`y7-compare`、`y7-history`。capture 保存完整 `World`；本次 binary 的 `sizeof(World)` 是 7,061,472 bytes。歷史包含目前有效 undo／redo ring entries 的全部 bytes、head／count／capacity／snapshot size／grouping／group_dirty，以及 group 開啟時的有效 group base。

未使用的 ring slots、record/unrecord scratch 與配置指標不算有效歷史內容，沒有宣稱整塊預留記憶體不變。契約 suite 實跑滿 32 槽與 redo、group base、真提交與 undo，並把一般 trace 的 observer 回應與官方 binary 逐回應對照。observer 不把 `cancelled:true` 自造為成功，也不把 native token 稱為 App lease。

observer 的 sidecar 記錄 compiler、flags、實際 `cc -MM` include 閉包及 executable SHA。顯式提供舊 binary 時必須驗 sidecar；無法驗證是 infrastructure。產品未呼叫測試 oracle。

## 產生器

`make_case(seed, index)` 在讀取產品回應前決定房間、參數、交易 family、交錯序列與是否啟用 identity ledger。啟用 ledger 時，128-bit `identity_epoch` 也由同一 RNG 最後抽出並寫進 case（Y522-1），重播與減例送出相同 bytes；本修正前保存的 case 沒有這個欄位，重播會回 `Y7_CASE_IDENTITY_EPOCH_MISSING`（infrastructure）。沒有因產品失敗重抽。幾何 family 另行抽取，避免與 lifecycle mode 固定綁定。

十種 mode 為單純取消、確認→undo→redo→冷開、錯 token、普通編輯後過期、undo/redo 後過期、同程序重開後過期、另存→取消→重開原檔、兩功能交錯、三功能交錯、拒絕普通編輯。R02、PF-6、R03 交叉覆蓋；engineering preview 是跨功能干擾者。

PF-6 先 suggest，再明選所有 `selectable && valid` 的 keys。suggestion 中的 rejected／omitted entries 原樣留在回覆中；不把「建議清單也包含拒絕列」誤判為產品必須允許選取全部 key。本片不另立 PF-6 幾何 oracle。

R03 房間為無孔矩形，隨機長寬、局部負座標、世界平移與高度、板寬／板長／厚度、gap、角材寬深、最大間距、精確有理 X、四個起角與兩個板長方向。測 v1／v2 的固定 tuple；`seam_retreat=none`、`r_butt=false`、opening rule 為 reject，不能把研究 oracle 的未合流政策當 main 功能。

結果明分：

- `accepted_differential`：可接受幾何，產品必須逐值一致。
- `documented_rejection`：超過當前 main 明示子域，例如既定 guide 容量或需 R-butt 的情形，仍驗拒絕型別與零寫入。
- `oracle_rejection`：原 oracle 的幾何／獨立檢查拒絕，完整保留診斷；不算接受差分或已完成確認。
- `infrastructure`：缺依賴、進場錯誤、程序異常、命令逾時、磁碟錯誤等，不能當成已確認產品反例。

原 Z2 的 `Z2_REFERENCE_CONFLICT` 是建構後的幾何衝突；來源 bytes 故障是精確碼 `Z2_REFERENCE_BYTES_CHANGED`。兩者不能混淆。

`property_y7_support.py` 由原 Z2 的成員足跡、板體與明示 D43 輸入重建完整承載列，不借用產品 support 或 Z2 bearing_runs 的數值。它走訪板材與角材共同覆蓋的開區間，遇第一個空隙停止，再合併相鄰同值段；保留精確有理 X、順序、重數及數值型別。無法重建 expected 或超出範圍列為 infrastructure；只有產品回覆與可建立的 expected 不同才是語意失敗。來源 case_id、main、Z2 身分及 input 全部嚴格綁定。

允許後到預覽被拒的交錯分支，若實際接受 R03，仍須通過完整 oracle 比較。固定 suite 另以真成功預覽驗這個分支，不能因 `allow_rejection` 就省掉成功輸出的差分。

本次 2,000 案原執行來源先完整封存，之後才加強 support 的逐值裁判；交付附上原來源與最終來源各自雜湊。全部保存的 R03 回覆以最終 checker 另做離線補驗；這不是重跑 native 或 Z2，也不覆蓋原先的語意失敗與 infrastructure。最終固定 CI corpus 另以最終 T 實跑。

## 手動搜尋、重播與減例

從 repo 根目錄執行；第一次會在暫存目錄編譯／驗證測試 observer：

```bash
python3 -B tests/fuzz_transactions.py \
  --seed 7101 --seed 7102 --seed 7103 --seed 7104 \
  --cases 500 --seconds 3600 --out /tmp/y7-search
```

這是每 seed 500 案，共 2,000 案；手動搜尋不在 CI 預設內。輸出目錄必須全新或空，重複 seeds 會拒絕。每案存完整 case、原 oracle 評估、逐命令 request/reply、失敗 marker、耗時及 transcript SHA；每案後原子更新摘要。開始／結束核對執行來源，保存 observer 原編譯 sidecar。

```bash
python3 -B tests/fuzz_transactions.py --replay /path/to/result.json \
  --out /tmp/y7-replay
python3 -B tests/fuzz_transactions.py --replay /path/to/result.json \
  --minimize-code Y7_OWNER_CANCEL_REACHABLE --seconds 90 \
  --out /tmp/y7-minimal
```

exit 0 為語意全過，exit 1 為完整觀察到的性質失敗，exit 2 為基礎設施／參數／未完成搜尋。一般外部強制中止仍保留 OS exit，不假改成語意紅。

減例先重現 baseline，逐項刪操作，只保留相同 marker，最後重新執行；任何 trial infrastructure 都阻止 minimal 聲明。缺 producer 或缺 stale 前置由純 plan validator 排除。`operation_1_minimal` 僅指合法 plan 域內的單操作刪除最小，不聲稱房間尺寸或 DSL 字串是全域最小。

每條 bridge 命令 3 秒、每案預設 20 秒（含 driver 的 case deadline）、bridge 關閉／kill 各自有界。Python oracle／輸出也受有限案例數與外層執行 envelope 約束；內層時間預算不是作業系統硬即時保證。正式長搜的完整外層命令與真正 exit 另附於交付原件。

## 固定 CI

H4 納入四個新增 suite，各自獨立登錄，沿用上游各 90 秒，不改其他舊預算：

| Suite | 新 child 上限 | 內容 |
|---|---:|---|
| `py:test_transaction_properties` | 90 s | 固定 seeds 的交易、兩版本 R03、原檔冷開及原生 owner 回歸；內部總預算 70 s |
| `py:test_y7_transaction_contracts` | 90 s | 真 observer、完整有效歷史、官方 binary 對照 |
| `py:test_y7_runner_contracts` | 90 s | 減例 marker／前置、CLI 原件保留與 infrastructure 分類；純測具控制 |
| `py:test_y7_leases` | 90 s | 真 JS＋官方 bridge；每 child 30 s |

宣告由官方 `--init-suite` 產生，僅為新 suite 設上述預算。全部仍為 `pending-ci-census`，未手填計數、成本或正式收據。套用端須待產品具名紅修正後，由真 `Native suite measurement` 導入 census/cost，再跑正式十二片／complete；不得為容納本片增加舊 job 時限或跳過紅測試。

## 已知紅與未驗項

第一類是既有 Z3 跨功能仲裁缺陷的再發現與範圍擴充：後到的 engineering／R02 候選覆寫前一個候選，舊 token 無法取消。真 R03 Session 的 lease 仍攔住編輯。修正屬 Y3；不能只清前端旗標使測試假綠。

這些回歸綁定 main 目前的回覆協議，沒有替 Y3 選定單槽或多槽。後到預覽被拒、或各 owner 都能取消，均可滿足它們。若另採有明示通知及可驗證原生終結回執的自動撤銷協議，必須連同 receipt／lease 狀態機具名遷移測具；只遺失舊 token 或只清 JS flag 不構成那種證明。

第二類是搜尋碰到存儲失敗後確認的 `dump` 假成功：World 中仍有一個已放置面，子程序寫出被拒時卻回 `ok:true,text:""`。固定回歸用 `RLIMIT_FSIZE=0` 觸發寫入失敗，正常控制得到完整 95-byte DSL；不聲稱重播了現場同一 errno。兩類都保持一般失敗斷言，沒有 skip／xfail；本片未修產品。

這些是 native／bridge／Node VM 證據，沒有完整 HTTP app、Chromium 或 L4 驗收。沒有測 #469 的 PF-6 App lease、瀏覽器 save-as 的 `.gcanvas` 附件、跨服務重啟回執恢復、任意執行緒排程、普通孔、凹室、柱樑、FT-02 或 R-butt 組合，也沒有使用者 L5。隨機搜尋不能證明所有交錯都正確；以交付摘要的實際 coverage matrix 為準。
