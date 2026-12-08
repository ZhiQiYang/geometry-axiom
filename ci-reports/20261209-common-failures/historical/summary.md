# #569 收據解除後的歷史套件分類真失敗

## 現況與第一失敗

本輪觀測的 PR #569 head 為 `25b5e5c804025f9c62a2e6db394d105d7e1bf111`，base 為 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。

- CI run：48048154070；job：147414591584，native (5/6)。
- Job URL：https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48048154070/job/147414591584
- Job log L437 顯示唯一失敗：`R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION`。
- 正式 artifact：`native-logs-5`，id 16162279085。
- Artifact ZIP SHA-256 已下載驗證：`b33913bf913edfaca58391dfbd833d548103e7ea91f84c47662832f344bb2b8c`。

原 suite stdout 顯示 31 項、30 過、1 失敗、0 skip。實際第一錯不是缺成本收據，而是 `tests/test_unittest_runner.py:1068`：

```
AssertionError: ... : R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS
```

堆疊走到 `derived_host_registry_adversary.py:73 replay()` 的未改動 baseline，尚未開始撤去成本的負測試。原 `native_registry.timing_profile` 已先驗證收據，之後的手列 `fragment_additions` 漏掉一個已正式登錄的新套件：

```json
{"unexpected_historical":["node:j5_r05_source_diagnostics"],"missing_historical":[]}
```

因此這是 **b：收據解除後露出的真測具失敗**。同時有 **c：沿用基底舊分類實作** 的來源：#569、main 16f 與共用修正基底 20e 的 runner 都是 blob `d69d92c5758efbb853914108a9aa4fc370c4ad88`。這不表示 main 本身同樣紅；錯誤由新套件進入該舊分類路徑時觸發。#569 無 H4，H4 測具修正不適用。

## 最小既有補丁與落點

採用 #561 H5 基底 commit `1ced3f4acea8218f88a61b6e41624db1f9557c74` 已有的單檔補丁；只採 `tests/test_unittest_runner.py`，不合入該 commit 的其他檔案。

- 原 blob：`d69d92c5758efbb853914108a9aa4fc370c4ad88`。
- 修後 blob：`2603146597bd0319f590f8f8c714183d0e608f9a`。
- Diff：單檔 +11 / -5。
- 共用最低落點：root 採 `20eaaae467d0b8988405e7f69356da0fd8c6e60e` 為 parent 建立一次 P3，再傳播適用分支。實際新 commit 與 CI 讀回由 root 的總報告記錄。

補丁以當前 `new/` 登錄列和原嚴格裁判已驗證的名稱交集，求出 `fragment_additions`。原 `timing_profile` 呼叫、所有既有具名存在／順序／成本正向斷言、最終成本字典相等檢查、歷史 315／321 套件數與時間預算都原樣保留。沒有修改公理、產品程式、catalog、adversary、expected、成本值、收據、timeout 或測試數。

本機 `git diff --check` 通過，實際檔案 blob 與上述既有修補來源完全一致；另一位代理已逐字核 diff、原負測具 blob 858b6fb8 與四份執行原件，獨立審核通過。

## T → P 親跑與原負控制

使用 #569 登錄中的完整兩檔 execution：

```sh
node --test --test-reporter=spec tests/test_derived_host_presentation.js tests/diagnostics/derived_host_canvas_contract.cjs
```

| 驗證 | T | P |
|---|---|---|
| 正式 artifact 的原 suite | 31 項，30 過／1 失敗，0 skip | 不以本機結果冒充新的遠端 CI |
| 本機原登錄兩檔 execution | 31 項，30 過／1 失敗，exit 1 | 31 項全過，0 skip，exit 0 |
| 原 adversary 直接執行 | baseline 被 R396 誤擋，官方 stdout 已證明 | exit 1，精確原收據拒絕標記，符合負控制預期 |
| 原 historical budget ＋ receipt provenance named mutations | — | 2 / 2，exit 0 |

直接負控制命令：

```sh
python3 -B tests/diagnostics/derived_host_registry_adversary.py
```

修後它仍先通過未 mock 的 baseline，再撤去 `node:derived_host_presentation` 真實成本指標。stdout／stderr 原件含唯一正確標記：

```
R205D_TARGET_NATIVE_RECEIPT: R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]
```

堆疊由 `test_workspace_historical_budget:985` 原呼叫進入 `native_registry.py:1103`，由原裁判拒絕。沒有靠改判準讓負測試變綠。

另外，最初便捷診斷只跑單一 JS 得到 25 項 24 過／1 失敗；它不是完整 registry execution。本報告的 T／P 結論採後來保存的完整 31 項原件。

## 範圍與已完成項目

獨立現況查核中，#560、#562、#563、#565 已含 #539 的等效 generic 分類，#561 已有本次採用的最小動態分類，這五張不重複修改。

#566、#570、#575、#569、#542 的 runner 與 main 相同，適用相同函式差異。#567／#574 另有 R13／H2 正向，#543 另有 V1／H1 正向；root 傳播時需保留分支特有斷言，只納入本次函式差異。這是來源查核與傳播範圍，不能替代各 head 修後 CI 讀回。

本修正不生產正式證據。包 35 的其他缺收據項仍維持 a；任何分支修後新 head 的正式來源有效性，以最後 CI 與原嚴格裁判讀回為準。

## 原件 blob 清單

| 原件 | Git blob SHA |
|---|---|
| 官方 node_derived_host_presentation.log | c8465ec6d906752cd45c410e86938ab43586c4e7 |
| 本機 registry-before.log，完整 31 項 | 7b9aa4d6eb63919406aea7a69bb617a63b51d146 |
| 本機 registry-after.log，完整 31 項 | d18041601b19bf7e003c7db97298643c2f106efb |
| adversary-after.log，原收據拒絕 | 2b78937828fb71cc98864b64516cfae6a3b30bff |
| historical-receipts-after.log，2 / 2 | 81bc1e1831814c4f21fbb3b06399a880fc872b44 |
| historical-dynamic-scope.patch | dee1b00c8e3aeabf0f3b24244ba5b2948d1577c5 |
| 獨立來源與 scope 查核 | a472efd74e0f96ab35248e9807fc3c589b40b47f |

所有本機原件位於 `/workspace/scratch/0765f6a4eaea/evidence/pr569/`。舊 #562 H4 報告已另更正為「單檔 25 項，正式 31 項另含 6 項當時未跑」，新版 lower-final-summary blob 為 `fda79ce90c192126ec8b18230c76f427b7182122`。
