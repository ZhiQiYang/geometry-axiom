# #543 pair-guide-order 撤回掛點過期：最小修正與實測範圍

## 結論

這是 #543 H1 readiness 重構留下的測具掛點過期。只修測具定位字串；產品、具名裁判、場景、timeout、宣告數與正式收據都不變。

原正式 suite 已親跑取得 T：21 項全部執行，20 passed、1 failed、0 skipped；唯一失敗為 pair-guide-order 撤回找不到舊來源句。P 已開始執行同一個正式 suite，但執行環境隨後斷線並 offline，未取得完整 P stdout、JSON 與結束碼。**P 完整結果未確認，不宣稱 21/21，不宣稱 pair-guide-order 已 killed。** 環境恢復時應補讀或補跑相同原 suite；此限制不代表原遠端 CI 已綠。

## 固定來源與根因

- 原 PR head：8f521106d7782731e9beff7fb9c03ffe2e7f0c62。
- 原 CI job：147419992255，native 1，L431；[原 job log](original-ci-native1.log)。
- 原測具 blob：b7a401e667ec9ef0068cdb5edb6496ae6ee41c02。
- 原產品 references.inc blob：72ed0ea8523aa89a5fe7d5ca402376fb53107650。
- 引入重構：308e88d930b5b9ea942721e7a24eb96f14a7c2df，parent 4b53ea8abc7a3abd705aaac05da710aa7c78e823。原 diff 明確將舊句換成新句，但未同步撤回定位。
- 原具名撤回來自 1c5b8d062a72fea18570ea68aee934c28c321d92。
- 已另讀修正分支 1ee086ee3ce7368baa1a6593b67812d1b9b1a405：上述測具與 references.inc 的兩個 blob 均與原 8f521106 相同。

舊測具撤回：
```c
if (ti>=0 && !placed[ti] && boundary_pair_index(w,(uint32_t)id)>=0) return false;
```

H1 現行等義守門：
```c
if (ti<ready->timber_count && !placed[ti] && ready->grouped[ti]) goto waiting;
```

ready->grouped 由同一 World 的 boundary pair 兩成員索引預先計算；不存在的索引改用 count sentinel。goto waiting 記錄目前 frontier 的 waiting 狀態後仍 return false。兩者都在組員尚未輸出時阻止引用其 A/B 的 guide 提前 dump，符合未改動的 D16a／I9／R4。

## 唯一修正

[P.patch](P.patch) 只有 tests/test_geo318_reading_a_oracle.py 的 before 字串 +1/-1；P 檔案 blob 為 f27302937863287468ae9c2418c122ff72bd68f5。

原 build_withdrawn 的 text.count(before) == 1 守門、只在獨立 TEMP 建撤回變體的機制、guide_roundtrip_run、assert_guide_roundtrip 都逐 AST 相同。原裁判繼續要求 boundary-pair end 早於 guide、載回成功、再次 dump 逐字相同。沒有新增可接受的失敗種類或跳過機制。

13 張最新 head 全數讀回：原 test blob 全相同，只有 #543 的 references.inc 是 H1 新版；其餘 12 張仍有原掛點，無需套此修改，也沒有發現本批其他 PR 已補此一行。[適用範圍](scope-13-prs.json)

## T 原件與 P 限制

固定 8f521106 薄樹按原 tests/binaries.py 新建 core／bridge，使用原 cc -std=c11 -O2、原 sidecar 和 require_fresh。兩個 binary 在 T 前後均 fresh。真 cc 預處理閉包 core 170 檔、bridge 197 檔，全部有固定 head Git blob 核對；共 208 個執行來源中 P 只改唯一測具，其餘 207 檔 bytes 未變。[來源／binary 身分](source-attestation.json)、[原建置 log](build.log)、[建置摘要](build-attestation.json)

使用正式 registry execution 的同一測具與 1200 秒上限；為保存原 runner 原件，加其原生 --json-out／--log 輸出參數。沒有修改原 runner、守門或預算。

- T：21 total/run，20 passed、1 failed、0 skipped，93.64 秒。原唯一失敗為 withdrawal must change exactly one site，正好是舊 pair-guide-order 字串。
- T 內其餘四個 native 具名撤回及 builder／checker 原控制仍保有各自原斷言的 baseline → withdrawn → restored 紀錄。
- P：已改唯一字串並啟動同原 suite；環境斷線前僅看到部分進度。完整完成狀態與最後 pair-guide-order 撤回結果未取回，不能將部分進度當成通過。

[T stdout](T-stdout.log)、[T unittest trace](T-unittest.log)、[T JSON](T-result.json)、[T 執行身分](T-attestation.json)、[原流程啟動器](run-original.py.txt)、[來源差異核對程式](prove-source.py.txt)

這是本機執行閉包的診斷，不是全倉庫正式 native census、ME 或 AE，也不是新修正分支的遠端 CI 綠燈。正式來源成本與證據是否仍相符須交包 35 依最後 head 由原守門判定。

## 已推送讀回

root 已將上述唯一測具變更推至既有 H1 codex 修正分支，commit [95f09c62](https://github.com/ZhiQiYang/geometry-axiom/commit/95f09c62ed9174a4986d6998830ff0b436069dff)，parent 97b3df62。遠端讀回單檔 +1/-1，blob f27302937863287468ae9c2418c122ff72bd68f5，原 claude ref 未動。P 完整實跑結果仍未確認；此推送不改變上述驗證限制。
