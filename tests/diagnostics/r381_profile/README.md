# issue #381 剖析：數百支角材時，單次完整重驗的時間花在哪

只有診斷，不改產品行為，也不是產品補丁。來源是 `origin/main` = `c788e9cb10592bb9ce7daf6c9f7e2c6a7bd8e728`；
量測機器是 4 核共用容器（同時有別的代理在跑），編譯器 GCC 13.3.0，`-O2`。
場景是官方 single family 的逐步歷史（`tests/geo300_scene_generator.py`，512 支，共 1043 條指令；128／256 支各 275／531 條）。

## 一句話

時間不是花在幾何計算上，主要是花在**記帳**：每重驗一次，大約有 9n 次「收集接觸事實」，每一次都把
全部 n 支角材各自登記成一條來源圖依賴，一輪下來是 9n² 次登記（512 支約 500 萬次）。這筆帳的開銷
（找節點、比對鍵、追加邊、配置記憶體）約佔全部 CPU 的一半，而且每條登記的單價會隨圖變大而變貴。
ChatGPT 第二版主推的 S2a（`geo_strip_intervals` 改成事件掃描）打在只佔約 2% 的地方，就算整段歸零
也達不到它自己設的 10% 門檻。

## 1. 三大重驗階段（CPU 計時器，`build_staged.py`）

一條指令在 n 支已放角材時的平均 CPU 毫秒數（取 n−7..n 的成功重驗），以及成長階數
（log2 比值：1 是線性，2 是平方）。`全歷史` 是整條 512 歷史裡的佔比。

| 段落 | n=128 | n=256 | n=512 | 階數 128→256 | 階數 256→512 | 佔比 @512 | 全歷史 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 一條指令合計 | 86.0 | 228.2 | 698.1 | 1.41 | 1.61 | 100% | 100% |
| `world_revalidate_candidate`（完整重驗） | 54.8 | 182.0 | 636.4 | 1.73 | 1.81 | 91.2% | 84.1% |
| ├ `reference_rebuild` | 18.3 | 67.6 | 271.4 | 1.88 | 2.01 | 38.9% | 32.0% |
| ├ `reference_check_all` | 16.6 | 54.3 | 184.8 | 1.71 | 1.77 | 26.5% | 26.3% |
| ├ `world_validate_derived`（幾乎全在 `wood_world_validate_members`） | 18.5 | 58.5 | 178.7 | 1.66 | 1.61 | 25.6% | 25.2% |
| ├ 其他 17 個前置/後置階段合計 | 0.87 | 0.96 | 0.92 | ≈0 | ≈0 | 0.1% | 0.3% |
| ├ 未分段的殘餘（含 `reference_capture_trial`） | 0.48 | 0.53 | 0.58 | 0.16 | 0.13 | 0.1% | 0.2% |
| 重驗之外（World 整塊比對/複製、候選、歷史） | 31.2 | 46.2 | 61.7 | 0.57 | 0.42 | 8.8% | 15.9% |
| 　└ ≥64 KiB 的 memcmp + memcpy（每條指令約 16.6 次比對、8.6 次複製 6.7 MiB 的 World） | 22.7 | 27.6 | 25.5 | ≈0 | ≈0 | 3.6% | 9.1% |

三個階段裡共用的熱鏈（巢狀計時，會跨上面三列）：

| 巢狀函式 | 每輪呼叫數 @512 | 呼叫數階數 | 每輪 ms @512 | 時間階數 256→512 | 佔比 @512 |
|---|---:|---:|---:|---:|---:|
| `collect_stop_faces`（current_geometry.c:5964） | 1526（≈3n） | 1.01 | 250.9 | 1.83 | 35.9% |
| `resolve_auto_span`（current_geometry.c:6167） | 509（≈n） | 1.01 | 88.3 | 1.98 | 12.6% |

指定要看的其餘函式，整條 512 歷史（1036 次重驗）的總 CPU：`boundary_pair_check_all` 1.3 ms、
`pf_support_rebuild` 0.8 ms、`space_construct`+`geo_enclosures_stage` 迴圈 0.8 ms（本場景沒有互頂組、鋪排、空間）。

## 2. 葉函式：自耗時間、呼叫次數、每輪成長階數（gprof，靜態 `-pg`）

`k_t`／`k_c` 是**單次重驗**的時間／呼叫數成長階數：用同一場景每輪的已放支數 p_i，解
「整條歷史總量 = c·Σp_iᵏ」在 256 與 512 兩條歷史間的比值（`gprof_order.py`）。
gprof 對每次呼叫加固定成本，被呼叫十億次的小函式會被高估，所以佔比以第 3 節的取樣為準，這裡用來看階數與次數。

| 函式（檔案:行，main） | 自耗 % | k_t | k_c | 每輪呼叫數 @512 |
|---|---:|---:|---:|---:|
| libc memmove/memcpy | 12.9% | 0.81 | – | – |
| libc memcmp | 12.1% | 0.70 | – | – |
| `wood_contact_collect_stops`（contact_world.c:202） | 8.4% | 2.08 | 1.00 | 2049 |
| `geo_source_edge`（kernel/source.c:304） | 6.5% | 2.81 | 1.94 | 約 502 萬 |
| `geo_eval_depend_hint`（kernel/source.c:405） | 5.8% | 3.06 | 1.97 | 約 480 萬 |
| `reference_contact_facts`（reference_sources.inc:736） | 5.4% | 2.18 | 0.99 | 4615（≈9n） |
| libc memset | 5.3% | 0.99 | – | – |
| `geo_source_node`（kernel/source.c:276） | 4.0% | 1.59 | 1.45 | 約 23 萬 |
| `reference_member_anchor_read`（reference_sources.inc:645） | 3.2% | 2.39 | 1.94 | 約 27 萬 |
| `reference_member_placement_depend`（reference_sources.inc:621） | 2.6% | 2.02 | 1.99 | 約 224 萬 |
| `app_member_reference_at`（references.inc:488） | 2.5% | 1.87 | 1.95 | 約 27 萬 |
| `app_contact_facts_prepare`（current_geometry.c:5861） | 2.3% | 2.46 | 0.98 | 4622 |
| `geo_strip_intervals`（kernel/geometry.c:639） | 0.9% | 1.94 | 1.00 | 512 |

`geo_source_edge` 每次呼叫的平均自耗：128 支 3.2 ns、256 支 5.8 ns、512 支 10.7 ns。呼叫數是平方，
單價還在漲（圖變大後記憶體存取變慢），所以時間階數（約 2.8）高於呼叫數階數（約 1.9）。

## 3. 取樣分類（gdb 回溯取樣，512 歷史，511 筆，誤差約 ±2 個百分點）

每筆取樣歸到最內層的非 libc 函式（libc 的 mem*/malloc/free 算給呼叫者）。

| 類別 | 佔比 | ChatGPT 第二版假說 |
|---|---:|---|
| 來源圖登記（節點/邊/依賴提示/配置釋放） | 46.4% | 30–50% |
| 接觸事實與擋面收集（facts、stop index、coverage、contact sources） | 20.4% | 15–35% |
| DTO 讀取與兩兩終驗 | 18.2% | 5–20% |
| World 整塊複製/比對/雜湊、候選與歷史 | 10.0% | （未列，含在「其他 <5%」） |
| 其他 | 3.7% | – |
| strip（`geo_strip_intervals` 與矩形/區域核心） | 1.4%（含子呼叫 2.0%） | 5–25% |

來源圖那 46% 的組成：`geo_source_edge` 本體 12.7%、`geo_source_ref_equal` 比對鍵 13.5%
（本體 6.8% + libc memcmp 6.7%）、`geo_eval_clear` 逐節點 free 4.7%、`geo_source_node` 4.7%
（含 malloc 1.8%）、`geo_source_grow` 的 realloc 複製 4.7%、其餘約 5%。
配置/釋放/realloc 合計約 11%；dirty 邊索引重建（`geo_source_edge_index_complete`）沒有出現在任何取樣裡。

## 4. 對照 ChatGPT 第二版（留言 7257442252）

| 它的判斷 | 實測 | 判定 |
|---|---|---|
| 完整重驗佔整體 90–99% | 512 時 91.2%；整條歷史 84.1%（重驗之外的 World 整塊比對/複製在小 n 時佔很大） | 部分對 |
| `reference_rebuild` 50–75% | 38.9%（全歷史 32.0%） | 錯（高估） |
| `reference_check_all` 10–25% | 26.5% | 部分對（略超上限） |
| `world_validate_derived` 10–25% | 25.6% | 部分對（在上限邊緣） |
| 其他階段合計 <5% | 重驗內其他 17 段 0.1%（連同殘餘 0.2%，全歷史 0.5%）；但重驗外還有 8.8%（全歷史 15.9%） | 重驗內對；整體漏了重驗外 |
| 互頂組、鋪排、空間在此場景為零成本 | 1.3 / 0.8 / 0.8 ms（整條歷史） | 對 |
| 單輪對 n 是平方（不是立方） | 三大段階數 1.6–2.0；沒有任何段落到 3 | 對 |
| strip 自耗 5–25%，「潛在 O(n³)」 | 1.4%（含子呼叫 2.0%）；每輪 512 次呼叫、每次 O(n)，單輪 n² | 錯 |
| S2a：strip ≥15% 才採；目標整體 ≥10%（238.50 s → ≤214.65 s） | 整段歸零的上限約 2%（約 5 s / 238 s）；達不到自己的門檻 | 錯（不該做） |
| 來源圖/登記/配置釋放 30–50% | 46.4% | 對 |
| collector/接觸排序/coverage 15–35% | 20.4%（其中 `wood_contact_collect_stops` 含子呼叫 8.0%、索引建置 3.1%） | 對 |
| 兩兩終驗與 DTO 5–20% | 18.2% | 對 |
| S2b-1：配置/釋放 + 邊索引重建 ≥20% 才做 | 配置/釋放/realloc 約 11%，索引重建 0 | 錯（門檻不成立；圖的成本在比對鍵與追加邊本身） |
| S2b-2：共用 face index，collector CPU 要省 ≥40% 且整體 ≥10% | `wood_contact_collect_stops` 整支歸零上限約 8% | 錯（整體 10% 不可能） |
| World 大塊複製是固定容量成本 | 每條指令約 25 次 6.7 MiB（sizeof(World)=7,061,472），階數約 0 | 對 |

## 5. 最耗時的前三段

### 第一：來源圖的依賴登記（全部 CPU 約 46%）
- 位置：`geometry-core/kernel/source.c:405` `geo_eval_depend_hint` → `:304` `geo_source_edge`；`:131` `geo_source_ref_equal`；
  呼叫者 `geometry-app/native/reference_sources.inc:621` `reference_member_placement_depend`（由 `:736` `reference_contact_facts` 逐支呼叫）。
- 成長：呼叫數每輪 n²（k_c 1.94–1.97），時間每輪約 n^2.8（單價隨圖變大而上升）。512 支時每輪約 500 萬次。
- 為什麼慢：每次接觸查詢（每輪 ≈9n 次，經 contact sources 的每次都開新 query，就是新的 consumer），對**所有** n 支角材的置放各登記一條依賴（同面與否都先登記）；
  每次登記先用 libc memcmp 驗證提示節點的鍵，再追加邊、更新 scope 復原紀錄；邊陣列靠 realloc 倍增，候選結束時逐節點 free。
- 行為等價的方向：同一 consumer 一次登記一整批（同序、同邊）而不是逐條；提示驗證改用固定長度鍵的內嵌比較或節點身分/雜湊預檢，
  完整比對只在不符時做；邊與節點改成候選專屬的連續區塊配置、整批釋放。邏輯邊數仍是 n²（現行來源圖契約下的下界），
  要真正降階就得改圖的拓撲，那需要使用者拍板。

### 第二：接觸事實與擋面收集（約 20%）
- 位置：`reference_sources.inc:736` `reference_contact_facts`、`current_geometry.c:5861` `app_contact_facts_prepare`、
  `geometry-templates/woodworking/native/contact_world.c:202` `wood_contact_collect_stops`（`:127` `contact_face_index_build`）、
  `contact_sources.c:130/176/224` contact sources。
- 成長：每輪呼叫 ≈9n 次 facts、≈4n 次 collect_stops，每次 O(n)，每輪 n²（k_t 2.1–2.5）。
- 為什麼慢：同一支角材在 span、端面、兩個 validator 裡多次取接觸事實，每次都重新準備全部 n 份 facts、
  複製區域、重讀承載面（`reference_host_read` 內還有整塊 memset），再重新排序建立擋面索引。
- 方向：同一候選、同一幾何版本、同一承載面內，facts 陣列與排序後的原始擋面索引只建一次，各查詢只套自己的 exclude/cap；
  每個 consumer 的依賴登記仍逐一照舊做，才能讓來源圖逐位元組相同。

### 第三：DTO 讀取與兩兩終驗（約 18%）
- 位置：`references.inc:488` `app_member_reference_at`（由 `member_reference.c:178` `wood_member_reference_compute` 逐支掃全部角材）、
  `reference_sources.inc:645` `reference_member_anchor_read`、`world_validation.inc:45/84` `app_anchor_memo_read`／`app_validation_member`、
  `references.inc:666` `reference_check_all` 與 `world_validation.c:7` `wood_world_validate_members` 的 j>i 配對。
- 成長：每輪約 27 萬次 DTO 讀取（k_c 1.95），時間 n²。
- 為什麼慢：每支角材求位置時，把全部角材逐一複製成完整 DTO 再判斷是否同面/先後；兩套終驗各自再做一次全部兩兩比較。
- 方向：在同一輪內先依承載面分桶，只對同面角材做 DTO 與兩兩比較；跨面者只保留現行必需的依賴登記（不改邊）。

（第四名是重驗之外的 World 整塊比對/複製：512 時 3.6%、全歷史 9.1%，不隨 n 成長；小場景時才是主角。）

## 6. 剖析建置與未剖析 bridge 逐位元組相同

`results/runs.jsonl` 的每一列：同一 n 的所有 bridge，stdout、stderr 與送出的指令（sent.txt）以 `cmp` 比對全部相同。

| n | 比對的 bridge | stdout SHA-256 |
|---|---|---|
| 128 | base、gprof、gprofs、staged、callgrind、fp（gdb 取樣） | `8af7f133…9600ef`（457,322 bytes） |
| 256 | base、gprofs、staged | `eeb44fdf…af301`（902,026 bytes） |
| 512 | base、gprofs、staged | `15384d64…7905b7`（1,795,845 bytes） |

512 支的 gdb 取樣那次在第 1012 條指令時被中斷（前一個工作階段中止），它的取樣只用來算佔比，不列入位元組比對。

## 檔案

- `run.sh`：一鍵建置四種 bridge、跑三個 n、做位元組比對與三份分析（本次的數據是用同一組元件腳本分步跑出來的）。
- `build_staged.py`：複製 `web_bridge.c` 與 `current_geometry.c` 到暫存目錄，以唯一位元組錨點注入 CPU 計時器（CRLF 原樣保留）。
- `drive.py`：逐條送指令、記錄每個回應位元組。`analyze.py`：計時器分段與階數。
- `gprof_table.py`、`gprof_order.py`：gprof 自耗/呼叫數與每輪階數。`gdbsample.py`、`stacks.py`、`cat_stacks.py`：gdb 取樣與分類。
- `results/`：本次實際輸出（文字）。原始 gmon、prof.jsonl、stacks 留在暫存目錄，沒有入庫。
