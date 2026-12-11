# R15 S2：最終 P 的既有模板回歸原件

最終結論請讀 `final-summary.json`，逐套採用哪一份原始報告由其中的 `selected_reports` 指定。`summary.json` 是第一輪留下的未完成摘要，刻意保留，不能拿它代替最終結論。

| 範圍 | suites | pass | fail | skip |
| --- | ---: | ---: | ---: | ---: |
| 明名木工：19 套 `py:test_geo261_wood_*` 加 `node:woodworking_frontend` | 20 | 240 | 0 | 0 |
| 既有 rectangular 三套 | 3 | 24 | 0 | 0 |
| domain/default/panel/compatibility/contact/assembly/finish_sources | 7 | 80 | 0 | 0 |
| 合計 | 30 | 344 | 0 | 0 |

這是選定的既有測試回歸，不是全部產品測試、瀏覽器驗收或正式 CI。30 份有效報告的 `acceptance` 全為 `false`，無環境失敗、crash 或 expected-count 差異，也沒有採入本地量測成本。

## 執行與保留方式

原正式 registry 檢查：

```sh
python -B tests/run_all.py --list --only py:test_geo261_wood_
```

在新增 suite 尚為 pending-ci-census 的狀態，原守門回報 `R386_NATIVE_EXACT_EXPECTED: py:test_r15_second_template_direction`，exit 1。原件保留於 `formal-registry-block.*`；沒有關閉守門、改既有 expected count 或手填成本。

每個既有 suite 使用原工具的正當局部量測模式：

```sh
python -B tests/run_all.py --build --measure-suite SUITE --report REPORT
```

完整 argv/cwd 在各 `.command.json`；returncode、時間及原始 stdout/stderr 的 bytes/SHA-256 在各 `.result.json`。各 `.report.json` 是原 runner 寫出的報告。`children/` 保存最終採用之子行程 log/json。

第一輪完成 24 套、290 項，最後 6 套在開始測試前被共用 `build.lock` 擋住，exit 2。第二輪 `retry/` 完成另外 3 套、30 項，最後 rectangular 三套再次被同一鎖擋住。這些未執行命令的 stdout/stderr/result 均原樣保留；沒有把環境阻擋算成產品失敗或測試通過。

第三輪 `retry-rectangular/` 僅補未執行的三套。其原 registry `execution.needs` 均為空陣列，測試本身會在隔離目錄編譯真 K/recipe，因此使用：

```sh
python -B tests/run_all.py --measure-suite SUITE --report REPORT
```

這次省略不需要的共用 `--build`，沒有改測試、來源新鮮度守門或 registry。三套合計 24 項全部通過。最終合併為 30 套、344 項全部通過。

## 來源與 binary

`source-before.json` 與各輪 `source-before/source-after.json` 保存 git head、全部 fingerprint 來源檔雜湊、編譯命令、當時可讀的 binary SHA-256 與 sidecar。整輪產品來源 fingerprint 沒有變化。

第一套 `01-py__test_geo261_default_native.stdout.log` 明確記錄 bridge 與 model-base 從舊指紋重新編譯到本次產品來源，並由原 runner 驗證來源和 binary SHA-256 相符。沒有把基準的舊指紋冒充本次來源。當時的 current fingerprints：

- bridge：`20f23b04d6b86bb884b9fb401052a99dd3b2610e81160e9476ccb518f16fa112`
- model-base：`08dbc69dd993f1907bb27823d2b8cf14e20017c74f489543a97a26ce8e28f004`

共用 `/tmp/geometry-tests` 在各輪之間有其他建置寫入的觀察：build lock 被占用、bridge sidecar 暫時不存在，最後又出現缺本片新增 native.c/h 的基準指紋。此事如實保留於快照，不宣稱最後的共享 bridge 快取仍是本片 fresh，也沒有刪鎖或修改它。執行測試時的原 runner fresh 檢查見各 suite stdout；最後三套 rectangular 直接在自己的隔離目錄編譯，無需此共享 bridge。所有測試使用的產品來源內容保持穩定。

原報告 commit SHA 有兩個：前 4 套紀錄 `7de48218d0fa98d49f7f4d4ab7663dde09d9f8f5`，後 26 套紀錄 `5abd3c61e2b945a1f662531c56968809c41255a9`。前者是 P 檔案已放入 working tree、尚未建立 P commit 的時點；原 SHA 不覆寫，是否同一份 P 由各輪來源指紋／檔案 SHA 證明。之後遠端重建 commit 的映射由主證據紀錄另存。

本次 P 檔案 SHA-256：

- `geometry-templates/suspended_ceiling/native.c`：`043cdcf6da04b555337dab56fa0a39fc284ef6c9cc317bea2566943a8e00ac3e`
- `geometry-templates/suspended_ceiling/native.h`：`9a9c5be380fb936729d22dd5d7ea2b2838f8e5bef4c22ecedee84fafbf50e0cb`

`verification.json` 記錄 30 個既有 suite 宣告檔案逐一與固定 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` byte 相同，並與各報告的 suite_binding SHA-256 相符；所有 `.result.json` 所指 raw log bytes/SHA-256 重算一致。此項只主張這 30 個宣告檔案；其他木工／核心檔案的完整不變範圍由主凍結清單另證。

`run_final.py`、`retry_incomplete.py`、`retry_rectangular.py` 是呼叫上述原 runner、保留原件及合併報告的暫存包裝程式，沒有修改任何產品或測試。
