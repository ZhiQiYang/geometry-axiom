# #543 pair-guide-order：環境恢復後的完整 P 補驗

本文件補充先前環境中斷、P 結果未確認的紀錄；先前原件保持原樣。現在已取得同一已推修正的完整 P 原件。

## 已驗結果

固定修正分支 head **95f09c62ed9174a4986d6998830ff0b436069dff** 的執行閉包，按原正式 registry 測具與原 1200 秒上限補跑一次：

- **21 total/run、21 passed、0 failed、0 skipped，exit 0。**
- 原 runner JSON：117.13 秒；unittest trace：116.969 秒；外層 launcher：117.279 秒。
- pair-guide-order 由原 **BOUNDARY_PAIR_GUIDE_ROUNDTRIP** 裁判得到 **baseline 0 → withdrawn 1 → restored 0**。
- 五個 native 具名撤回均有完整 0 → 1 → 0：pair-candidate、pair-validation、pair-preview、pair-impacts、pair-guide-order。
- 原 builder／checker 控制也保留原具名裁判與三階段原輸出。
- 沒有重跑已完整取得的 T，沒有改來源、斷言、golden、timeout 或任何守門。

因此此修正的本機 T → P 現在是 **20/21 → 21/21，兩次皆 0 skip**。T 唯一失敗是舊 pair-guide-order 掛點不存在；P 更新該一行定位後，撤回仍由原語義裁判確實檢出。

## 為什麼能精確對應已推 head

環境重置後，原 /tmp／/dev/shm 樹及未完成 P 原件已不存在。本次依已封存的 208 檔 Git blob 清單重建同一隔離執行閉包，唯一採入的程式差異為已推測具 blob **f27302937863287468ae9c2418c122ff72bd68f5**。

GitHub compare 8f521106d7782731e9beff7fb9c03ffe2e7f0c62 → 95f09c62ed9174a4986d6998830ff0b436069dff 只有四檔：

1. geometry-guide/公理層-閱讀器.html
2. tests/test_geo318_reading_a_oracle.py
3. tests/test_unittest_runner.py
4. tests/test_workspace_view_server.py

與本 suite 的 208 檔執行閉包取交集，**只有 tests/test_geo318_reading_a_oracle.py**；其餘 207 個來源與原 8f521106 完全相同。注意正式執行器是未改動的 tests/_unittest_runner.py。

原 tests/binaries.py 重新建置 core／bridge，沿用原 cc -std=c11 -O2、sidecar 與 require_fresh。兩個實體 binary SHA-256 和先前 T 所用 binary 相同；原 launcher／runner 在執行前檢查 fresh，收尾亦 fresh。執行期間取得的來源／binary 身分與結束後逐項一致。身分原件已明示其第一份 snapshot 在 suite 開始後取得，不把它誤標成較早的量測。

## 原件

- [完整 P stdout](P-recovered.log)：含五個 native 撤回、builder／checker 原控制。
- [完整 P unittest trace](P-recovered-unittest.log)
- [原 runner JSON](P-recovered-result.json)
- [執行命令、1200 秒上限與前後 fresh](P-recovered-attestation.json)
- [208 檔來源清單](P-recovery-source-attestation.json)
- [執行期間身分](P-recovered-identity-before.json)
- [結束後身分](P-recovered-identity-after.json)
- [最終 head 差異／執行閉包交集](P-recovered-head-comparison.json)
- [恢復後原建置 log](P-recovered-build.log)
- [恢復後原建置摘要](P-recovered-build-attestation.json)
- [原流程啟動器](P-recovered-run-original.py.txt)
- [身分核對程式](P-recovered-capture-identity.py.txt)

這是對已推修正 **95f09c62** 的本機原 suite 補驗。它不是 #543 原 PR 遠端 CI 綠燈，也不是全倉庫正式 native census、ME 或 AE。新 codex 修正分支的遠端 CI 狀態仍由主報告獨立列出。
