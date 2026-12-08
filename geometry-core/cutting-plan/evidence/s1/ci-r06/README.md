# R05 S1：R06 掛點修復證據

## 已確認的來源差異

原 R06 執行為 [run 48032488738](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48032488738)，實際測試 head `c56b0cea1de07ae82b4a2d59e40506bbce42c513`。artifact 名稱內的 `be4873f96305ed94a79c6efca2d24aa159f55151` 是該次 PR event 的 merge SHA，不是另一個已通過的產品 head。

以 `git show` 核對，#540 基底 `b3b21eb8216b717e6723cc310628b4047021bafe` 與主線 `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的 `geometry-web/project-store.js` 都仍有三處舊掛點；其 LF SHA256 同為 `c0981913d15b8586848f039031e215afda615f1169db44e84896d0ff37b15840`。本片產品 head 及該次 merge 的 LF SHA256 為 `6f2374f612d4525f250d61ba76e872fec234ffeaa0340f123d800217b7fdff83`，因本片加入計量集合的相容格式而發生以下差異：

| 原掛點 | 本片實際來源 | 受影響突變 |
| --- | --- | --- |
| 選項鍵 `['cutting']` | `['cutting','takeoff']` | `r06_main_drop_k1_options_call` |
| card 允許格式只有 `CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT` | 另含 `TAKEOFF_FORMAT` | `A01-format`、`A02-manifest` |
| room candidate 允許格式只有 `ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT` | 另含 `TAKEOFF_FORMAT` | `r06_main_room_required_for_repeat19` |

故本次掛點失敗由本片修改來源、未同步精確 needle 所致。修復只同步這些 `before`／`after` 片段：card 的破壞內容仍為 `if(false)`；K1 突變仍為 `if(false && ...)`；room 突變仍強迫沒有 room candidate 的特定格式遭拒。突變 ID、命名斷言、執行器驗證、基線及 restored 判準均未放寬或停用。

## 原始結果與修復後前檢

| 證據 | 實際結果 | 可支持的結論 |
| --- | --- | --- |
| [card archive job 147360791726](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48032488738/job/147360791726)；`job-147360791726.log` | 基線 7/7 通過；第一個突變前 `text.count(old)==1` 實得 0，runner exit 1 | 原 card 突變未進入執行 |
| [browser mutation job 147360792315](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48032488738/job/147360792315)；`job-147360792315.log` | Chrome warmup 成功、partition controls 11/11 通過；兩個 needle 為 0，runner exit 2 | native mutant 未執行；後續 browser baseline／mutants／restored 步驟跳過 |
| `r06-anchor-T-red.log` | 原 `python -B tests/bay_repeat_mutation_check.py --check`，exit 1 | 兩個 R06 掛點確實失效 |
| `r06-anchor-P-green.log` | 同一原命令，exit 0 | BR01–BR16 的原掛點與命名斷言前檢通過 |
| `card-anchor-T-red.json` | 原 runner 的 `text.count(old)==1` 逐 needle 前檢：2 個為 0，其餘 5 個為 1 | card 原掛點失效；這份 JSON 是靜態前檢輸出 |
| `card-anchor-P-green.json` | 同一前檢：7/7 個 needle 均恰有 1 次 | card 掛點命中；沒有另跑完整 card runner |

所有附檔由調查暫存區逐位元組複製。兩份 job log 是 GitHub connector 回傳內容的文字落檔；兩個 ZIP 為下載的原始 Actions artifact，已與 API 宣告 digest 核對：

| 原始 artifact | ID | ZIP SHA256 |
| --- | --- | --- |
| `r06-card-archive-mutations-be4873f96305ed94a79c6efca2d24aa159f55151` | `16154153035` | `92a4dab3ad9f45a36ac8a6284caaaf60bec19c424a7faae1aa5b16c426d4a6fd` |
| `r06-browser-mutations-be4873f96305ed94a79c6efca2d24aa159f55151` | `16153384469` | `fce08c92df7661f54af0e806128b7b655c19148e5ba955a157877ec2f8edade1` |

`files.json` 保存本目錄附檔的實際 bytes／SHA256。已同步的單一 architecture exclusion source pin 為 `run_archive_mutations.py` 的 LF SHA256 `4e949cf2b4154a85df286eb6133f2e140ed571ea17730bebd378c93defec6f68`；分類及理由不變。

## 證據限制與尚待正式 gate

上述綠色結果只證明原前檢命中。它們**不是 killed mutation、browser baseline／restored 或整體 R06 通過證據**；不得以 partition controls 的模擬輸出或前檢替代真實突變結果。修復發布後仍須由原 R06 workflow 在新 head 重跑。

另外，本片新增測試改變原 mutation oracle 的輸入閉包；舊 ledger 的 78 個 stale 紀錄不能以改寫 head／hash 方式沿用。正式 `Mutation evidence` workflow 可用 `workflow_dispatch` 在新 head 的分支啟動，沒有自訂 inputs，包含 architecture 產物、全部 mutation shards、原 strict check 與完整 binary/raw proof。成功後依既有 `evidence_records.py adopt`／`check`／`materialize` 流程採入，再跑原 `python -B tests/mutate.py --check`。本目錄不宣稱該完整 gate 已完成。
