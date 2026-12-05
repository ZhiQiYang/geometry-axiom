# H7 明列登錄與現行成本反例

固定 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，公開 #546 `456ea974bfab2f812ec7db867ab809811390c794`，隔離修正 `478113cdb126dd75045e4b7f82d1bb80faa9c160`。原審查的 A 指出 R205D 的展示預期與 H7 無關，B 指出 R396 以自動分類取代逐套明列。修正回復 main 的展示 JS、現行登錄反例與其原始成本引用，保留既已採入的內容定址收據。R396 以 main 的原判準逐套列入 H7 的八個名稱、順序、測數與成本；歷史 cohort 的互斥比對也回到 main。[原審查](https://github.com/ZhiQiYang/geometry-axiom/pull/546#issuecomment-7430780631) · [八路徑差異](https://github.com/ZhiQiYang/geometry-axiom/compare/456ea974bfab2f812ec7db867ab809811390c794...478113cdb126dd75045e4b7f82d1bb80faa9c160)

| 在相同雲端執行的操作 | 公開 #546 | 隔離修正 |
|---|---|---|
| 執行原 R396 歷史預算 | 通過 | 通過 |
| 加入未列名、具有正式採入成本的第九個 suite | 原 `timing_profile` 核得 2,000 ms，R396 仍通過 | 同一成本通過原驗證，R396 以 `R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS` 點名這個 suite |
| 撤去第九項後重跑 | 通過 | 通過 |

第九項是先前正式量測的 `node:b188-stagger-refusal`。測具從固定 `ed97478b84abebc15fe9116549c5f20277c1f760` 暫時加入它的原始 JS、宣告、成本與完整收據，逐一重算 Git blob。兩樹使用相同四份資料，未註冊的新名稱、收據與成本均可由 [逐階段結果](summary.json) 核對。

修正候選的 `tests.test_unittest_runner` 19/19、原註冊 R205D 展示套件 31/31、原 R447 6/6。從目前檢查樹撤出已存在的 `node:derived_host_presentation` 成本，得到 `R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]`，還原後 R396 通過；main 原版 R205D 反例也獲得同一具名拒絕。在兩個歷史 cohort 重複登記同一名稱時，原 R380 差集斷言轉紅，還原後通過。

首版 `9b8232f739640e0b40d0e6aa4a9cf84f638abcb6` 的第九項已在 R396 遭拒，但 unittest 截斷了差集訊息。首版順序也使原 R447 的偽成本先在 R386 遭拒，該套件要求的 R396 錯誤未觸及。修正版用集合差異指出未列名稱，並在進入 321 套歷史預算前，先檢查明列清單，再用原 `timing_profile` 驗全部收據。原 R447 五組撤回各得到 0／1／0。對已列名的 H7 adapter 暫將規劃成本從 2,000 降至 1 ms，原 `timing_profile` 與 R396 均實際觸發 `R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN`；將原成本逐 byte 還原後兩者再通過。

八套合法的 H7 自測分別通過 13、8、19、10、44、20、33、10 項，共 157/157、無略過。這批實測綁定 #546 的 `456ea974`；H7 後續新的瀏覽器自測需依相應的正式量測更新 pin。[受測原件與摘要](candidate.json)

每次工作都保留原 GitHub ZIP、官方 digest、下載後的 SHA-256、每個成員的 bytes 與 SHA-256。[47472084623](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472084623) · [47472857213](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472857213)

這批驗證涵蓋 R396、R205D、R447、八套 H7 自測資料及其登錄。完整產品 CI、突變與合入 main 的驗收另隨正式分支進行。
