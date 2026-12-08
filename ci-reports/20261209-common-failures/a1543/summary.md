# 目前狀態：此候選已由原 PR 作者方案取代

原 PR 最新834961bb已保留原derived-host／source-timber規劃上界，沿用原A1固定預算斷言。本輪97b3df62動態投影方案不再需要，已由[e54c27f0](https://github.com/ZhiQiYang/geometry-axiom/commit/e54c27f01cd992c81f159cb46d3518d941617145)從最終修正分支移除，分支樹與原PR完全相同。不要再採入該候選。原19/19、31/31及兩負控制仍是先前候選的歷史實測，不能冒稱原作者新head整體CI已綠。[取代理由與原規則核對](superseded-by-author.json)

以下保留先前診斷與實測紀錄。

# #543：A1 正式成本更新後的歷史測具真失敗

## 固定來源與官方首錯

- 原 PR head：`8f521106d7782731e9beff7fb9c03ffe2e7f0c62`，`claude/h1-capacity128-20261202`。
- 官方 CI run：48049723539，attempt 1。
- native (1/6) job：https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419992255
- native (2/6) job：https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419992306

native (1/6) 原 artifact `native-logs-1` id 16166755688，44,440 bytes，下載 SHA-256 與 GitHub metadata 一致：

```
deb1ccf707c5df22531ae90f2e39150a975a93d11001e386266b3dd09264fe92
```

原 Python runner 19 項、18 過、1 失敗、0 skip；原 unittest stdout 明列：

```
node:derived_host_presentation: expected 30000, actual 6000
py:test_derived_host_read_model: expected 21000, actual 21000
A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS
```

native (2/6) 的 `native-logs-2` id 16166285951，50,465 bytes，SHA-256 也已驗：

```
34b6481160d2baf0edf57a72973badda69cb4eb6ed835eeb67231e50626d3b46
```

其原 derived_host stdout 是完整 31 項、30 過、1 失敗、0 skip。失敗名稱雖為 `R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION`，第一實際原因同樣是未 mock baseline 中上述 A1V4 成本不相等，尚未走到撤去收據的負控制。

## 根因與最小修法

這是 **b：合法新收據解除前置關卡後露出的測具失敗**。新正式 node 成本是 6000，歷史測試卻硬綁先前量測的 30000。原嚴格 `native_registry.timing_profile` 已通過，不能把這一紅再列為缺正式收據，也不能將收據或常數改成互相迎合。

本輪已完成 generic 歷史分類的 fixfork `54109f0bb87706267ac581d9c4bd8702c5bb7c7e`，runner blob `b9915f6f3e03b037a73f4fca5b023fc11add1338` 仍保留該硬碼斷言；本機固定此完整 fork 也重現同樣失敗。

最小 P 只改 `tests/test_unittest_runner.py` 的 A1V4 成本比較：從本函式已取得的原 strict `verified` 投影出 A1V4 期望成本，再和 `added` 的相同套件投影對照。

```diff
-        self.assertEqual(A1V4_ADDED_COSTS,
+        # Refreshed official receipts may change the observed upper bound.
+        # The strict result remains independent of the added-cost mock seam.
+        self.assertEqual({name: verified.get(name) for name in A1V4_ADDED_SUITES},
                          {name: added.get(name) for name in A1V4_ADDED_SUITES},
                          'A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
```

修改量為單檔 +3 / -1；原 A1V4 存在／數量／順序檢查、原 `timing_profile`、完整 `verified == added`、V1／H1 正向斷言、歷史 315／321 數量與預算全部保留。原成本常數、正式成本檔、收據、測試數與時限沒有修改。

- 修後來源 blob：`2adeaa77249877c96e2bf62e31c256a637cf6fa4`。
- 原 adversary 來源 blob 仍為：`858b6fb81acff2fb59f13a2e290042602714d494`。
- 已上傳的修後 blob 與本機 `git hash-object` 完全相同，`git diff --check` 通過。
- 本 agent 未推 commit 或 ref；root 已在最新 H1 fixfork parent 追加 commit `97b3df62adcdd10708d0ecf70e657a10015795e2`，父 commit `1ee086ee3ce7368baa1a6593b67812d1b9b1a405`。已讀回該 commit 只改此單檔 +3 / -1，來源 blob 與親跑 P 完全一致。

## 原指令 T → P

所有下列親跑均使用本輪固定的完整 `54109f0bb87706267ac581d9c4bd8702c5bb7c7e` source tree，P 只套上述單檔差異。

| 親跑 | T | P |
|---|---|---|
| `python3 -B -m unittest test_unittest_runner -v`，cwd tests | 19 項，18 過／1 失敗 | 19 / 19，0 skip |
| 原 registry 兩檔 Node execution | 31 項，30 過／1 失敗 | 31 / 31，0 skip |
| 原 adversary 直接執行 | 原 baseline 被 A1V4 誤擋 | 原收據裁判正確拒絕，預期 exit 1 |
| 額外 added 成本投影負控制 | — | 6000 → 6001 被原 A1V4 命名斷言拒絕，前後 baseline 都綠 |

Node 完整原登錄指令是：

```sh
node --test --test-reporter=spec tests/test_derived_host_presentation.js tests/diagnostics/derived_host_canvas_contract.cjs
```

原負控制沒有修改，命令：

```sh
python3 -B tests/diagnostics/derived_host_registry_adversary.py
```

P 後的唯一正確拒絕標記：

```
R205D_TARGET_NATIVE_RECEIPT: R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]
```

堆疊仍由 runner L998 的原 strict 呼叫進入 `native_registry.py:1103`。額外控制只 mock `native_shards.added_suite_costs`，將 node 成本由 6000 改為 6001，沒有 mock strict 裁判。結果在 `A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS` 明確拒絕；控制前後 baseline 通過，strict 成本與全部收據不變。這證明兩側未變成同一個 mock 值的循環驗證。

兩位代理已核對候選邏輯；upper 完成最終獨立審核，親讀實際 diff、19／31 項紅綠與兩個負控制，並獨算修後來源 hash，無阻擋。

## 範圍與後續 head

另外 12 張範圍 PR 都已重新讀取當前固定 head 的 node 成本檔，全部仍為 30000：#560、#562、#563、#561、#566、#567、#570、#574、#575、#565、#569、#542。只有 #543 採入 6000；本次 P 限 H1 fixfork，不複製到其餘 12 張。完整 head／成本／收據 SHA 查表另存 `a1-cost-scope.json`。

測試進行期間 root 另追加 reader 修正 `1ee086ee3ce7368baa1a6593b67812d1b9b1a405`，parent 為上述 54109f。已讀回該 commit 只改 `geometry-guide/公理層-閱讀器.html` 的三處 trace。A1 現收據 `76c43beb78956ea766831f9cb93549f2504567dd15aebe9817aca4a0f3595cb5` 綁定的只有以下兩個檔案，均未被 reader 或本次 runner 修正改動：

| 收據綁定檔 | 本機 Git blob |
|---|---|
| tests/test_derived_host_presentation.js | 268da402f562e80a4a7f93c9bca368ddd12a6f40 |
| tests/diagnostics/derived_host_canvas_contract.cjs | 56157282ea8f966967312b28e11857daa127aa44 |

本報告如實記錄親跑 base 54109f，不把局部測試結果擴大成最新 fork 整體 CI 已轉綠。root 負責最新 head 的最終 CI 讀回。

## 原件 blobs

| 原件 | Git blob SHA |
|---|---|
| 官方 Python unittest stdout | 8b4be55f36d66c061e856266c962c32ce01de701 |
| 官方 Python counters JSON | b83e51be94bbdbcf59e18dfa042a8835ad1405d9 |
| 官方 derived_host 31 項 stdout | 13cfb562af795529196750d0365f117e24fea27e |
| runner-before.log | 2d39ff5704521a430c7fde838769cb31ea9744dd |
| runner-after.log | cc8d63fbc7ce74cc7e208ab66093a067d1ff4972 |
| derived-before.log | 363b4cb4bd96e033d3b8ce384794b6f43ae1c3b3 |
| derived-after.log | 15ecab3adc9144f21d323fe3cba4545e43e97dc5 |
| adversary-after.log | 3c5510fc63a095c365816a044f76b84a0fada11a |
| cost-seam-after.log | 11bd02dff6dc6666003f09c199693be80f2399f2 |
| cost-seam-control.py | 99c3f926bdc7486518c592999f84c68d6d243942 |
| a1-verified-cost.patch | 2d1bce229fdbd183265e876faa35cf2c21dc8f43 |
| a1-cost-scope.json | 91aa5caf9343d342f75eb0515015478c392f7f1b |

全部原件已封存為上述 GitHub blobs；本機 raw 副本位於 `/workspace/scratch/0765f6a4eaea/evidence/pr543-a1/`。環境重連期間本機 summary 寫入未完成，交付採此已封存報告。診斷控制沒有加入 repo 的正式測試或 registry。
