# PR #531：保留 R17 基準，驗證目前精確測數 20

## 問題與範圍

基底是 `47addb859c7604d8b8a741ad44ac2ce4b7662401`。該 head 已採入五項撤回與 H02b，並以正式具名 amendment 將 `py:test_boundary_pair_host` 從 19 改為 20；但 `NativeShardCoverage.test_partition_covers_actual_suite_registry_once` 仍將目前 registry 與 R17 的原始 19/12/8/7 直接相比。因此這是 #531 自身的計數遷移遺漏，不是列車合流造成。

本修正只在該方法中複製 R17 四套宣告，從 host 的整數 count 扣除 H02b 這一個明確新增案例，再執行原 19/12/8/7 字典的完整等值斷言。原字典、mode/unit、其他三套測數及 `R17_COMPLETE_EXPECTED_REGISTRY` marker 不變。對合法整數 count，`count - 1 == 19` 恰好要求目前 count 為 20；19、21 都拒絕。沒有改歷史測試方法、suite 數、時限、成本或產品政策。

五項撤回依據：[#550 決策第 12 題](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7439230242)。H02b 與撤回 commit 為 `9493bd5af84c57de5799ab6fd5b9cd81c280d3e9`。原 19→20 runner 紅綠、正式 `--amend-suite` 原件及精確補丁見 [#531 既有補丁](https://github.com/ZhiQiYang/geometry-axiom/pull/531#issuecomment-7511121348)；本片不重寫它們。

## 原 target 的實跑證據

`driver.py` 在基底所需原檔的隔離來源快照執行真正的 unittest 方法：

```python
unittest.TextTestRunner(...).run(unittest.TestSuite([
    checks.NativeShardCoverage('test_partition_covers_actual_suite_registry_once')
]))
```

修正前後只替換 snapshot 的 runner 檔並重新匯入。19／21 負控制只包裝 `checks.run_all.load_expected`：先呼叫真函式、deepcopy 全部宣告，再改 host 的單一 count。原 `build_suites`、registry/amendment、成本、分片與 workflow 驗證仍執行；每次負控制要求包裝器恰被呼叫一次，離開後用真正 count 20 復測。

| 階段 | 執行方法數 | failures | errors | skips |
|---|---:|---:|---:|---:|
| 原 runner，count 20 | 1 | 1，R17 marker | 0 | 0 |
| 修正 runner，count 20 | 1 | 0 | 0 | 0 |
| 修正 runner，注入 count 19 | 1 | 1，R17 marker | 0 | 0 |
| 還原真 count 20 | 1 | 0 | 0 | 0 |
| 修正 runner，注入 count 21 | 1 | 1，R17 marker | 0 | 0 |
| 還原真 count 20 | 1 | 0 | 0 | 0 |

六份 `.raw.txt` 是原 `TextTestRunner` 輸出，SHA-256 列在逐 bytes 保留的 `proof.json`。其中 `actual_exit` 是 driver 將 `result.wasSuccessful()` 映成的 0／1，並非六個獨立子行程的 OS 退出碼。driver 的最後斷言通過才整體成功。

- 原 runner SHA-256：`9fc2f54676c8f9227b211d15bc5c8234fd03bc75f580a657606d18c6fb276282`。
- 修正 runner SHA-256：`91c22c2bcd7b9027834164c94cbff2f6a0d0e2a24efd7fa6c99977719a348275`。
- 修正 runner Git blob：`2ac1aff74176905b04a328c415268ba58945d552`。
- `proof.json` SHA-256：`bec8c33bc4a116c9fb513a2f1f8fa1588efc9460e45d0704b85b2c76f2490dac`。

可在另備的完整登錄／成本來源快照（基底固定為上述 47addb）重放：

```sh
python3 -B driver.py --root <47addb-source-snapshot> \
  --patched-runner <this-commit-tests-test_unittest_runner.py> --out <new-output-directory>
```

driver 會修改該隔離 snapshot 的 runner，勿把正在使用的其他工作樹當作 `--root`。

## 驗證界線

這是單一原生分片契約測試的局部驗證，`acceptance:false`。本次沒有執行 `test_boundary_pair_host`、任何 C 二進位、整個 runner suite、完整 native 六片、瀏覽器或 Windows。AST 的 20 個方法與精確 H02b 名稱核對只用來確認來源案例，不冒充執行 20 案。頂層測試檔改變後，必須在新 head 重產並採入所需 mutation 證據，然後由原自然 CI 判定。
