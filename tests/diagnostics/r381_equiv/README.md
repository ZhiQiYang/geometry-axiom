# #381 等價優化：固定場景、原始位元組與配對計時

這是診斷量測 driver，不編譯產品、不修改正式測試，也不調整任何既有期限或斷言。
給定兩支已編譯好的 bridge，以同一份 repo 資料、同一個 logical CPU 依序跑
**before → after / after → before / before → after**。每個主場景各有三次 before 與三次 after，
不丟棄第一筆、不做暖身扣除、不選最快值。

```sh
python3 -B tests/diagnostics/r381_equiv/drive.py \
  --before /absolute/path/to/before-bridge \
  --after /absolute/path/to/after-bridge \
  --root /absolute/path/to/geometry-axiom \
  --out /absolute/path/to/new-evidence-directory
```

需要 Linux、Python 3.11 以上，以及 `cmp`。兩支 binary 應由相同 compiler、flags 與 build
流程產生，差別只在受測 patch。`--root` 固定提供 generators 與 golden；每一支 child 的 cwd
也都是此處。`--out` 必須尚不存在，以免覆寫任何失敗資料。可用 `--cpu N` 指定目前 affinity
允許的核心；省略時選第一個允許的核心。child stack 固定為 16 MiB。

## 場景與來源

| 名稱 | 固定來源及流程 |
| --- | --- |
| `f1_111` | PR #496 head `58a6744fcf7b4f40d877c65ebb7e1ae5f1ce40f3` 的 `x7_scenarios.py::f1_definition` / `f1_copy(lines, 1, 1, 0, 0)` 與 `x7_benchmark.py::run_sample` 原生匯入流程。直接 import 受測 repo 的 `geometry-core/framing-template/core-probe/gen_scenes.py`，只選既有 golden 的 F1 客廳，核對八排法支數 `[95,97,96,98,108,110,109,111]`，取 layout 7。這是含凹角與孔的 F1 111 支場景。 |
| `single512` | #381 剖析分支 `de0ab192fb12eceaca048452c172f558b61d873a` 的 `tests/diagnostics/r381_profile/drive.py::stepwise`。直接 import 受測 repo 的 `tests/geo300_scene_generator.py`，`build(512, "single")`，逐句建立後走拒絕、刪除預覽、確認、undo、redo、最後 undo。保留原本 **1,043 指令、1,041 ok、2 false-ok**。兩個 false-ok 是第 513 支容量拒絕與有效刪除預覽，皆明確檢查，沒有刪除原剖析的拒絕控制。 |

F1 先使用 before bridge **在量測樣本之外**產生一次共用 canonical `before` / `final` fixture，
原始對話也完整留在 `fixture-preparation/`。隨後所有樣本使用同樣的絕對路徑及原始輸入 bytes，
執行 `loadfile`、`dump`、`objects`、`references`、原生另存（含 flush/fsync）、載入空場景、
`load-prepare`、確認預覽零寫入、`load-confirm`、`undo`、`redo`，並比對生成器提供的 111 支
獨立幾何。這是場景匯入工作流，不是 R03 framing-template 生成。R06 新增 111／世界 113
的流程不是此處 F1 fixture，本 driver 沒有將兩者混用。

512 保持舊剖析對話本身，不用較短的整份 `loadfile` 取代逐句歷史；另檢查拒絕不改世界，
undo/redo 與結束時 dump/objects/references 正確復原。它不取代現行
`test_geo261_timber_capacity_host.py` 更完整的拒絕、pending-redo 與冷載入測試。

同一對話中的歷史復原，依正式 capacity history 測試的語意，比對完整 `dump.text` UTF-8 bytes；
另外核對 `definition_sha256` 相同，確認 commit、undo、redo 的 receipt 與 dump revision
每次合法加一。`dump` 整包 JSON 含目前 revision，不能要求 undo 回到舊 revision；只有拒絕
零寫入才比整包 dump。`objects` 與 `references` 沒有全域 revision，最後仍保留完整內容比較，
其中 references 也核對 dump 的定義指紋。這些場景內狀態檢查不影響下面跨 binary／跨輪的
完整 stdout 位元組差分；所有 revision 與其他欄位依然原樣參與 `cmp`。

來源連結：

- [#381 第三版依實測熱點設計](https://github.com/ZhiQiYang/geometry-axiom/issues/381#issuecomment-7264334215)
- [#381 原始 profile driver](https://github.com/ZhiQiYang/geometry-axiom/blob/de0ab192fb12eceaca048452c172f558b61d873a/tests/diagnostics/r381_profile/drive.py)
- [#496 F1 fixture](https://github.com/ZhiQiYang/geometry-axiom/blob/58a6744fcf7b4f40d877c65ebb7e1ae5f1ce40f3/tests/diagnostics/x7_scenarios.py)
- [#496 公開匯入量測流程](https://github.com/ZhiQiYang/geometry-axiom/blob/58a6744fcf7b4f40d877c65ebb7e1ae5f1ce40f3/tests/diagnostics/x7_benchmark.py)

## 量測與逐位元組差分

每個 child 固定 **600 秒**上限，每條 command 固定 **60 秒**上限，退出等待也受 600 秒總限。
失敗、逾時、訊號中斷、異常 exit、非預期回覆及任何 `cmp` 差異均回傳 nonzero；部分證據保留。
`os.wait4` 是唯一 reap child 的地方，直接記錄該 bridge 的 `ru_utime`、`ru_stime`、
`ru_maxrss`（Linux KiB），沒有拿 thread 累加 rusage 或混入 fixture 生成、Python 分析、`cmp`。

- `report.json`：機器／CPU affinity、repo HEAD/status、binary 與 fixture hashes、執行順序、
  每一輪 user/sys/wall/peak RSS、配對改善率、median、全部 `cmp` 結果及採入門檻。
- `<scenario>/round<N>-<before|after>/meta.json`：完整 command 文字、順序、成功／拒絕、
  每條 wire wall 秒數（寫入開始到收到完整 JSON 行，JSON parse 在這段之外），以及每行 stdout
  offset／length；512 最後 200 條原始建置指令 wall 全值也保留在總報表。
- 同目錄 `sent.txt`、`stdout.bin`、`stderr.bin`：原始輸入、原始輸出、原始錯誤輸出 bytes；
  不改 token、不修路徑、不去 CR、不重排 JSON、不正規化。每場景其餘五份都以 `cmp --silent`
  對第一份 before，比對三個完整 stream；因此也要求跨輪可重現。
- `fixtures/`：兩個生成器的輸入、F1 canonical before/final、F1 獨立預期幾何、512 meta。
  F1 每一樣本另留 `saved.scene`；所有回覆原件仍以 `.bin` 為準。

child 的整體 wall 包含啟動、對話往返、Python 檢查與退出等等待；user/sys 才是 bridge 本身
的 CPU。F1 的 save-as 額外計時含 dump、寫檔、flush 與 fsync，記在該 command row 的
`native_save_as_s`；勿把這個值與純 bridge CPU 混為一談。全部樣本依序執行，不同時跑 benchmark。

## 固定採入判準與解讀界線

第三版 A1 預算固定為 `13.5% × 40% = 5.4%`。本 driver 用 **512 完整對話的 bridge user CPU**
計算每輪 `(before - after) / before × 100`，要求三輪方向都改善，且三個配對改善率的 median
**至少 5.4%**，否則 exit nonzero。F1 三次原值與改善率完整列出，沒有另訂或放寬 F1 時限。
通過這個診斷門檻只表示本次測量與 bytes 差分支持 A1，不能代替正式測試、獨立審查或其他 gate。

**沒有宣稱 X7 預算通過。** 本 driver 沒有執行 #496 的全部場景／排料／CSV 量測，也未修改或
重新解釋 `x7_budgets.json` 的既定操作上限。T 的效能預算測試與正式全套驗證須另外執行。
