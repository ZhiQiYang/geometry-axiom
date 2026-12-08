# #381 A1 等價優化結果：L2 draft，效能未達採用門檻

**本輪沒有交出可採入的 A1 優化。** T 與 P 已推到 `codex/381-equiv-opt-20261209`，
保留在 [draft PR #573](https://github.com/ZhiQiYang/geometry-axiom/pull/573)。
兩個候選都通過完整位元組差分，兩次正式單機三組量測卻都未達動工前固定的
**512 paired user CPU median ≥ 5.4%**。因此停止本輪 A1 採用，保留失敗原件，
不下修門檻、不用尾段或平均值替代、不把不同機器／不同 P 的樣本拼成一組。

本紀錄是 **L2：已實作、待審查的未採入候選**，不是 L3 合流或 L4 App 驗收。
#381 保持開啟；後續切片不能依賴本候選為已採入基線。
本輪沒有新的使用者拍板題，也沒有更動公理、圖契約、重驗規則或既採 A 案。

## 1. 固定來源、盤點與選片

- [第三版設計](https://github.com/ZhiQiYang/geometry-axiom/issues/381#issuecomment-7264334215)；
  [設計巡檢](https://github.com/ZhiQiYang/geometry-axiom/issues/381#issuecomment-7324133172)。
- 開工時固定 main：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。
- 原 profile：`de0ab192fb12eceaca048452c172f558b61d873a`。
- #496 固定 head：`58a6744fcf7b4f40d877c65ebb7e1ae5f1ce40f3`，open/draft。
- [完整盤點](INVENTORY.md) 核對當時 87 張 open PR 的 changed-file 清單，再讀相關產品差異；
  沒有將檔名碰巧重疊算成已完成，也沒有宣稱完成 87 張 PR 的整張審查。

A1／A2／A3／B1／B2／C1／C2 的第三版完整切片在該快照都未做。
#394 歷史 ring／host-only-once、#416 精確回傳 bytes 的 bay 解碼重用、#431 JSON ASCII
寫出快路徑已在 main。#496 的 template staging 及 X7-S1 預算仍在途，沒有 A1 comparator。
九份相關產品檔案在第三版設計基準與本輪 main 的 Git blob 相同，詳見盤點。

本輪只選 **A1：4／5／17 bytes 的精確短鍵比較**。沒有把 hash 迴圈、slab、批次依賴、
compact DTO、少重驗一次或改來源圖混進來補足效益。

## 2. T → P 與受測來源

| 階段 | 遠端提交 | 說明 |
| --- | --- | --- |
| T | `26f3c0672bb1015465a463a206689919ae6f054a` | 原 comparator 下三項測試只紅在具名工作預算；兩項語意差分先通過。 |
| P 起點 | `1da3b15470f94b402294be0bf657057688521713` | 精確短鍵 comparator。 |
| P v1 | `f5b7347b2398e841aeded932aca9e17dec9276c2` | 兩層 helper inline；後續正式量測 head 為 `f9ecf56b…`，產品 bytes 相同。 |
| T 證據保存／診斷 | `41e0a8e4de2f817e3e93a218c7fd9432a17fd4ab` | 完整圖 gzip 保存及逐塊解壓全 bytes 比較；未改斷言或限時。 |
| 正式 census／cost | `efcbf86a7781467e849b9be50aa2f3fe9a17d064` | 由原 importer 導入官方量測；保留歷史原件。 |
| P v2 | `961dd08c738daed22ca08cdc4ed009e217e20bfa` | 5／4 分支分開，5／17 以完整區塊 XOR 後 OR 判零。 |
| 原 0／1／0 CI wrapper | `49a838553ded3bc216e8bc23cfa70ce92ae07419` | 只新增原 suite → 原撤回 → 原 suite 的執行與原件封存，產品與 T 不變。 |

最終受測產品仍為 v2；此結果文件之後的文件提交不冒充新的量測 head。

| 綁定 | SHA-256／Git tree |
| --- | --- |
| v2 source.c SHA-256 | `1782c72d0ec93e93ab39e7750b6ba9ea9400ac44d0b555052134434c6ae0367d` |
| 最終 T，14,398 bytes | `c6138e853810f55bcfcf97a92dde47831f9aa32f01163c7a1655493c0032ff83` |
| v2 產品提交完整 tree | `069ee48ae70cc64b0a4920a0c34cf8b04dec2e2d` |
| v2 K tree | `c4467982d6185bb2da8c12099d95612f41fd3cca` |
| 原 REVIEWED_KERNEL_TREE | `f0ceb5f778e97c5af86e642a77bdbcf75af49fbb`，未改 |

### 等價理由

產品只改 `geometry-core/kernel/source.c` 的共同 exact comparator。
provider、key_size 與合法零長先依原守門判定；非零鍵讀取位置不變。

4 bytes 用 memcpy 複製到 uint32_t；5 bytes 比全部 4+1；17 bytes 比全部 8+8+1。
memcpy 允許未對齊來源且不違反 aliasing；每次讀取都不超過原 key_size。
v2 將每個區塊的 XOR 以 **OR** 合成：結果為零的充要條件是每個區塊都相同；
沒有會相互抵銷的區塊 XOR，也沒有 hash／pointer／ordinal 身分替代。
整數相等不依賴主機端序。其他長度保留原 memcmp。

沒有新增配置、cache、圖節點／邊或 callback；也沒有更動 node／edge／hint 的更新次序、
第一錯誤、已成功 prefix、封存／重設、source evaluation 或重驗入口。
這是語意等價的理由；它本身不構成效能達標證據。

## 3. T 的內容與可否證工作預算

T 共有三項：

1. 每個短鍵 byte、未對齊位址、不同 provider／length、同地址改內容與長鍵 fallback，
   對獨立固定的原 memcmp comparator 比較完整 transcript。
2. 小圖的完整 ordered nodes／edges、descriptor／context／state／status／value、
   provider callback、失敗 prefix、reset／seal transcript。
3. 官方 single 111／512 的實際載入 prefix 與最後宣告／放置：完整產品輸出及完整內部圖
   逐 byte 相同，另驗具名 `R381_KEY_EXACT_SHORT_COMPARE_WORK`。

大圖在 provider-owned 值釋放前序列化，使用原公開列舉順序；不序列化指標或 padding。
完整圖以 gzip 保存，差分逐塊解壓比每一 byte、原始大小、讀取總長及 EOF。
以下 SHA 供原件定位，**沒有用 hash 取代完整差分**。

| Transcript | 原始 bytes | SHA-256 |
| --- | ---: | --- |
| keys | 666,495 | `756028ab895229243144c6f34fd4dd28b3e2d8857b1a8025e5074cf2c7ad59b9` |
| 小圖 | 24,692 | `794caa8f65e374606d717cc3fba193032afe1726e7884cb2dfd5940b0d0633d8` |
| single 111 完整圖 | 42,777,215 | `89aaa7376f753a8621e3a9d6977f7472a0a672937b6551a4e6eb8aa769187d18` |
| single 512 完整圖 | 644,237,139 | `aa46972c831e88b073d985fc6229c99051ea418bac8efa89fcfc4c7ecb814b1e` |

工作量以 C 層實際比較操作計數，不宣稱等於最終 libc 呼叫數。
完整身份比較數前後相同，只讓定長短鍵免走 generic memcmp 分支：

| 場景 | 4／5／17／其他長度的完整比較數，前＝後 | generic 分支前 | generic 分支後 |
| --- | --- | --- | --- |
| 111 | 391399／499521／165637／860 | 391399／499521／165637／860 | 0／0／0／860 |
| 512 | 8374507／10140606／2464719／4072 | 8374507／10140606／2464719／4072 | 0／0／0／4072 |

T 的 single 111 與計時的 **F1 layout 7、111 支**是不同場景，不混稱。

### 正式原測試與撤回

| 驗證 | 固定來源／官方 run | 實際結果 |
| --- | --- | --- |
| 最終 T | [48043083355](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48043083355)，v2 head | 3/3，0 failed／skipped；suite 20.105302095 秒，runner 100.258401527 秒。 |
| 原 capacity suite | [48043461399](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48043461399)，v2 head | 10/10，0 failed／skipped；suite 458.319423437 秒，runner 556.095494506 秒。 |
| 原 0／1／0 | [48044905156](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48044905156)，49a8385 | **0 → 1 → 0**；三階段 wall 31.393104686／27.588282815／27.427052074 秒；`withdrawal_accepted=true`、`inputs_stable=true`。 |

中間撤回只把私有拷貝 comparator 退回原版；完整 bytes 比較仍先通過，
唯一紅燈是具名工作預算。編譯失敗、逾時、signal kill 或 diagnostic exit 2 均不算成功撤回。
四個漏比 byte 的額外負控制不取代這個原 suite 撤回。

最終 T 的正式 census 是 3 tests；原 importer 得出的 65,000 ms 是分片排程成本，
不是放寬時限。原 suite **1,200 秒**、bridge child **600 秒**、
小 client **30 秒**、compile **300 秒**都保留。
既有 source-index 的兩處修改只把同一 mutant 注入錨點對應到新 helper；
原斷言、預期、語意失敗點和時限未降低。

## 4. 正式配對量測的方法與完整數值

兩次各自在**一台機器、同一 logical CPU 0**，用 GCC **13.3.0**、`-std=c11 -O2`
分別編譯固定 main 與候選。兩份 checkout 的 cwd 各自正確，使用相同相對 entry，
binary 放在 checkout 外。stack 16 MiB；每個 child 600 秒、每 command 60 秒。

實際 -MM 產品閉包各 197 個路徑，196 份內容相同，唯一變更是 source.c。
before／after 的來源、binary、fixture、compiler 與 machine 記錄均保留。
依 **before → after／after → before／before → after** 執行，不去掉第一筆、不選最快值。

F1 111 走原 #496 layout 7 的凹角／孔場景及原生匯入、dump／objects／references、
另存 flush/fsync、load prepare/confirm、undo/redo，共 17 commands。
512 保留原 profile 完整逐句歷史 **1,043 commands、1,041 ok、2 false-ok**，
包含第 513 支容量拒絕、刪除預覽／確認、undo／redo／最後 undo。
沒有以較短 loadfile 替代該歷史，也沒有稱為 R06 的新增 111／世界 113 或 App 預覽耗時。

每次實驗各 12 個正常結束的樣本；兩場景各六份完整 stream 對第一份 before，
合計 **30 次原 cmp 全通過**。下載後又獨立重核全部 12 份 meta
（exit=0、wait_status=0、cleanup_kill_sent=false）、command 數、stream 大小／SHA，
並再做 30 次全文 bytes 比較；兩個版本皆通過。
重核收據見 [downloaded-evidence-verification.json](results/final/downloaded-evidence-verification.json)。

| 每份樣本原始 stream | F1 111 bytes | 512 bytes |
| --- | ---: | ---: |
| sent.txt | 381 | 50,265 |
| stdout.bin | 305,433 | 1,796,099 |
| stderr.bin | 0 | 93,054 |

512 的 stderr 是原件的一部分，完整參與差分，沒有刪除或假設為空。

### v2：本輪最後候選

[正式 run 48042478208](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48042478208)，
after `961dd08c738daed22ca08cdc4ed009e217e20bfa`；
runner `GitHub Actions 1000037253`、**Intel Xeon Platinum 8573C**。
表內時間以秒表示，顯示六位小數；完整原精度見 [原 report](results/final/v2/report.json)。

| 場景／輪次 | 實際執行順序 | user 秒 前 → 後 | sys 秒 前 → 後 | wall 秒 前 → 後 | peak RSS KiB 前 → 後 | user 改善 |
| --- | --- | --- | --- | --- | --- | --- |
| F1 111／1 | before → after | 0.781737 → 0.777747 | 0.137601 → 0.128288 | 0.944298 → 0.919314 | 121704 → 121656 | 0.510402% |
| F1 111／2 | after → before | 0.787642 → 0.777506 | 0.125101 → 0.125081 | 0.927800 → 0.915445 | 121584 → 121568 | 1.286879% |
| F1 111／3 | before → after | 0.784233 → 0.776331 | 0.132870 → 0.131055 | 0.930050 → 0.920171 | 121776 → 121588 | 1.007609% |
| 512／1 | before → after | 196.248416 → 190.486585 | 14.070456 → 14.053633 | 210.557755 → 204.784243 | 500796 → 500816 | 2.935989% |
| 512／2 | after → before | 193.942513 → 189.285250 | 14.006459 → 13.907459 | 208.181226 → 203.430315 | 500732 → 500736 | 2.401363% |
| 512／3 | before → after | 194.766750 → 191.808925 | 13.985694 → 14.090449 | 208.989385 → 206.144312 | 500724 → 500832 | 1.518650% |

512 paired median **2.401362614% < 5.4%**；range **1.518649872%–2.935988538%**，
樣本標準差 **0.715757822 個百分點**。三輪方向雖皆改善，固定 gate 仍失敗，driver exit 1。
F1 median **1.007608708%**，range 0.510401836%–1.286879064%，標準差 0.393302999 個百分點。

### v1：前一完整候選，也未採用

[正式 run 48037140479](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037140479)，
after `f9ecf56b74f59924c78492814a5e2e9b1bbd6993`；
runner `GitHub Actions 1000037164`、**AMD EPYC 7763**。
完整原精度見 [原 report](results/final/v1/report.json)。

| 場景／輪次 | 實際執行順序 | user 秒 前 → 後 | sys 秒 前 → 後 | wall 秒 前 → 後 | peak RSS KiB 前 → 後 | user 改善 |
| --- | --- | --- | --- | --- | --- | --- |
| F1 111／1 | before → after | 0.505695 → 0.516977 | 0.137734 → 0.131758 | 0.657272 → 0.663246 | 121640 → 121604 | -2.230989% |
| F1 111／2 | after → before | 0.521759 → 0.510527 | 0.129436 → 0.128378 | 0.674607 → 0.651846 | 121492 → 121616 | 2.152718% |
| F1 111／3 | before → after | 0.515262 → 0.515493 | 0.132553 → 0.132612 | 0.660914 → 0.661258 | 121704 → 121640 | -0.044832% |
| 512／1 | before → after | 207.530541 → 197.831413 | 17.527116 → 17.752511 | 225.317460 → 215.845422 | 500784 → 500856 | 4.673591% |
| 512／2 | after → before | 211.319744 → 198.302975 | 17.919469 → 17.539024 | 229.499537 → 216.084646 | 500664 → 500804 | 6.159751% |
| 512／3 | before → after | 210.745452 → 201.256893 | 18.047469 → 17.685024 | 229.065451 → 219.200370 | 500776 → 500728 | 4.502379% |

512 paired median **4.673590669% < 5.4%**；range **4.502379012%–6.159750506%**，
標準差 **0.911488230 個百分點**；同樣 driver exit 1。
F1 median **−0.044831561%**，range −2.230989035%–2.152718017%，標準差 2.191855993 個百分點。

兩次都是各自同機配對，**v1 與 v2 使用不同 CPU**。
不能用跨 runner 的絕對秒數或改善率差，推論 XOR／OR 改寫造成速度退步。
兩次 baseline binary 的 SHA-256 相同：
`dd9b70f046d6596e1fc80f4f5143d27825b5789fda55923d1a2aa5f63e8f52f7`。

### 512 最後 200 個原 statement 的 wall 合計

這是補充量，不替代整段 user CPU gate；每個 statement 原值都在 report。

| 版本／輪次 | before 秒 | after 秒 |
| --- | ---: | ---: |
| v1／1 | 98.120049523 | 93.474450074 |
| v1／2 | 99.715833867 | 94.913781395 |
| v1／3 | 99.081104241 | 94.587225246 |
| v2／1 | 88.188498007 | 84.547744313 |
| v2／2 | 86.940469139 | 85.009191167 |
| v2／3 | 88.425688160 | 85.256750058 |

v2 尾段 paired median 改善 3.583730212%，仍不能替代 5.4% 的 user CPU 判準。
sys／RSS 都逐筆保留；可用 quota／memory counter 資訊隨 machine 原件保存，
讀不到的欄位記 unavailable，不把它解讀成零或聲稱固定頻率／無其他負載。

## 5. 為何停止這輪，而不是再換門檻或繼續試變體

正式 GCC13 binary 已確認四個 comparator 位置全部 inline，5／17 的 XOR／OR 生效，
讀取範圍仍是 4、4+1、8+8+1。未發現「其實沒有內嵌」之類足以解釋缺口的問題。

部分 callsite 仍有比較結果先轉 bool 再判斷的 `sete/test`；但 node-hint 的 5-byte
已直接依 OR 結果跳轉。沒有這些指令占 CPU 比例或分支誤判證據，不能推導它能補足
v2 與門檻約三個百分點的差距。合併 metadata guard、冷置零長或可選完整 hash 不等預篩，
只能保留為下一輪尚未證實的假說；本輪沒有實作或量測它們。

沒有把 node 內嵌 key／slab（A3）或有序批次（A2）塞入 A1。
依第三版可否證條款，本輪結論是 **等價已證、A1 效益目標未證成、不採入**。

## 6. 其他驗證、環境失敗與未確認項目

正式採用在效能 gate 已被阻擋；以下不以舊版本通過或局部成功填成整體全綠。

- v1 原 Mutation run [48034805353](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034805353)
  的 10 個 job（含七 shard、aggregate、architecture）皆 success，但 **run conclusion 為 cancelled**。
  原 aggregate：152 筆／149 active，killed 143、crashed 1、equivalent 5、retired 3。
  這是舊 head 的官方結果，不替代 v2；本機未再次核驗七份 shard binary ZIP。
- v2 原 Mutation／Architecture run
  [48042856330](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48042856330)，
  台北 **2026-12-08 19:20:58** 最後快照：architecture、plan、core-1/2/3/4 success，
  bridge-1/2/3 in_progress，aggregate 尚未產生。整體完成 **未確認**。
  沒有對未達效能門檻的 P 執行 local adopt／freshness。
- v2 Win32 mingw build [48042489986](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48042489986)
  已成功；Windows MSVC 原生執行、Windows 實機、App 操作、完整 six-shard／browser 合流驗收、
  #496 全部 X7 場景與預算 **未確認**。
- K tree 與原 reviewed pin 不同，仍需獨立審查；本片沒有更新 pin。
  v1 原 pin test 曾以原斷言失敗；v2 原 pin test 的實際執行未完成，不能冒充已跑。
- 本地 v2 曾直接觀察 118/118 與 151/151 原套件通過，以及四個漏 byte 控制各 0/1/0；
  其 raw 未及保存即遇 executor 重置，故不列作可下載的正式驗收收據。
  v2 ASan／UBSan keys／graph 曾 exit 0，但最後 stdout bytes／stderr 空值核對未取得結果，
  **完整 sanitizer 驗證未確認**。LeakSanitizer 受 ptrace 環境限制，未確認。
- 本地原 registry check／98 項 self-tests 曾 exit 0，validator bytes 不變；
  該成功 raw 同樣因重置遺失，不宣稱當前 checkout 已重新採證。
  正式 new-suite census／cost 原件與 importer 收據已提交，不能把 registry 檢查當全套產品通過。
- 本地 GCC14 共享機器的多個計時嘗試有中斷／不完整，沒有一組完整三 pair 512 可採。
  本地 v2 大圖也出現 child signal -9，原因未確認，沒有稱為已證實 OOM。
  invalid withdrawal diagnostic exit 2 沒有冒充有效 0/1/0；正式 v2 CI 的有效原 0/1/0 已另取回。
  所有已保存失敗原件與有效原件分開保留，不裁掉慢值。

## 7. 原件索引與可重查性

下面 ZIP 均實際取回、核對 GitHub 官方 size／digest。
[配對數值摘要](results/final/paired-measurements.json) 是明確標示的衍生摘要；
v1／v2 的 [原 report](results/final/v1/report.json)、[原 report](results/final/v2/report.json)
與原 CI summary 均原樣保存，不把手寫收據當官方結果。

| 官方原件 | Artifact | ZIP bytes | ZIP SHA-256 |
| --- | ---: | ---: | --- |
| [v1 配對量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037140479/artifacts/16159855249) | 16159855249 | 2,883,508 | `cf7ce047528219b7fbd9e30d3c2540eda911cc2be1a59ec1b65b0974b765c984` |
| [v2 配對量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48042478208/artifacts/16161710070) | 16161710070 | 2,884,852 | `bcabbab4544be60f46b43e944b22d6f0e4a1bbe62420442a7843de09b0a94738` |
| [v2 T](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48043083355/artifacts/16159653512) | 16159653512 | 1,795 | `003e9c90b21e1e6bf559899ea7da312c6d0a902759157f244a6f8a511c4df5b3` |
| [v2 原容量](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48043461399/artifacts/16160478372) | 16160478372 | 3,252 | `f778ef7416b6e459cb050c1f1ff8329ea6a91ef0001607c8f923a650b71a8384` |
| [v2 原 0/1/0](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48044905156/artifacts/16160901886) | 16160901886 | 62,340,951 | `8c9f7a60d03fd8a8694aa3e5216e379f5a076ace44618b7bb8cb84f9359ec167` |

撤回 ZIP 內原 tar.gz 為 62,335,376 bytes，
SHA-256 `4b47915ab6f35ffa18ab617d49f54aafb35a369ee9d0630aee095e53fdd619fb`。
完整原 stdout／stderr、圖、build／source inputs 與各 phase receipts 保留在其中；
[原 CI manifest](results/final/withdrawal-v2-manifest.json) 記錄實際 0/1/0 及各階段來源綁定。

另外已交付三份持久封存；GitHub artifact 有到期日，這些封存保留原 ZIP 與其他本輪原件。
下載連結隨對話交付，repo 不嵌入私人檔案權限或短效 signed URL。

| 封存檔 | bytes | SHA-256 |
| --- | ---: | --- |
| r381-local-evidence-20261208.tar.gz | 145,314,910 | `cf90a387a94f685fad5ea425281b473f03b39e7ecf5569f826a3109c52e45c57` |
| r381-official-equivalence-evidence-20261208.tar.gz | 74,921,356 | `d51f7f64706aea795a5a1c032b94ab97387aef8c57fee28101c549fd8d7c7394` |
| r381-mutation-architecture-evidence-20261208.tar.gz | 5,645,273 | `dbe068fb6b36aa72eeb727d8c9198e15386f335012e2565715b34c6d9522ba4e` |

第一份是 v1 本地已保存的有效／無效嘗試，不包含後來遺失的 v2 raw 或 registry 成功 raw。
第二份含兩版完整計時 ZIP、T／capacity／原 0/1/0 原件與對應原 metadata／logs。
第三份是截至封存時取得的舊 Mutation aggregate 與兩版 architecture 原件，
不是 v2 全 Mutation 完成收據。

## 8. 可重現入口

依 [README](README.md) 與原 workflow：
先用最終 T、原 withdrawal 診斷驗 0/1/0，再以相同固定 main、compiler、closure 與全部三 pair
驗效益。任何新 P 應有自身完整量測；本輪兩個 failed gate 不能改寫成其成功證據。
本輪沒有再開同一 P 的替換量測，也沒有合併。
