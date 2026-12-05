# L5：固定 head 的接續與組車

本片擴充 `evidence_train.py`，交付基底是 main
`43d7e01f98515d894cbd3a539391efcb0cc51e7c`。
規則來源是 [issue #536 L5](https://github.com/ZhiQiYang/geometry-axiom/issues/536)、
[EVIDENCE-CANDIDATES.md](EVIDENCE-CANDIDATES.md) 與原工具的完整性契約。
這是準備／報告工具；`merge_ready` 永遠為 false，不能取代正式 CI 或同 head 終審。
權限與攻擊面見 [L5-PERMISSIONS.md](L5-PERMISSIONS.md)。核可範圍只到報告模式（決策包 5a）；
publish 與 `resume`／`train` 的準備都預設關閉，要使用者另准後設 repo 變數
`L5_PUBLISH_APPROVED=true` 才會執行；未設時只有 `mode=report` 會跑。

## 入口與輸出

只使用標準函式庫、Git 與既有證據 adapters。workflow 為 `l5-continuation.yml`，
只開 owner 的 `workflow_dispatch`；`mode=report`、`prs=all`、`publish=false` 是預設值。
`resume` 接續一張或全部 PR；`train` 必須明示順序，例如 `512,501,521`。
這個例子不是對這三張當前可發布的承諾，應先看固定 snapshot 的報告。

本機取得公開資料及只報告的入口：

```sh
python3 -B .github/scripts/l5_continuation.py snapshot --snapshot /tmp/l5-snapshot.json
python3 -B .github/scripts/l5_continuation.py fetch --snapshot /tmp/l5-snapshot.json --repo /tmp/l5-inputs
python3 -B .github/scripts/l5_continuation.py report --snapshot /tmp/l5-snapshot.json --repo /tmp/l5-inputs --prs all --output /tmp/l5-report.json
```

`snapshot` 固定 main 與所有 open PR 的完整 SHA、head repo/ref、base ref，前後重核 main；
`fetch` 不 checkout PR、不執行 PR 程式。已具完整物件的本機 repo 可直接作 `--repo`。
Git 至少須提供 `merge-tree --write-tree -z`，缺物件、未知格式或 Git 失敗須明列未驗／拒絕，
不能把取得資料失敗當成來源衝突。報告 JSON 包含完整 head；Markdown 是其摘要。

只報告使用獨立暫存 `.git`，借用來源 object directory 的位元組；新 merge objects 留在暫存庫。
來源 refs、index、工作樹、config 不改，不執行來源 hooks／merge driver／filter。
實測 Git 可能更新已存在的 alternate loose object 的 mtime；來源路徑、bytes、inode 不變，
但不能宣稱本機可寫掛載的 metadata 完全不動。workflow 把 `/inputs` 掛成 readonly；
本機若也要求 metadata 不動，應使用同一容器入口及唯讀來源掛載。這不影響原 assemble 的獨立物件庫契約。
它不是可攜式產物，暫存庫隨報告結束刪除；真正組車產物仍沿用原工具的獨立物件庫，沒有 alternates。

`prepare` 會間接執行候選裁判，**必須在無憑證、無網路的隔離環境內執行**。
完整可重跑的 Docker 啟動參數在 workflow；不能把 `without_credentials()` 當作容器替代。
容器內的核心命令如下，輸出目錄必須尚未存在：

```sh
python3 -B /trusted/.github/scripts/l5_continuation.py prepare --snapshot /snapshot.json --repo /inputs --prs all --mode resume --run-id 123-1 --output /out/candidates
python3 -B /trusted/.github/scripts/l5_continuation.py prepare --snapshot /snapshot.json --repo /inputs --prs 512,501,521 --mode train --run-id 123-1 --output /out/candidates
```

兩條是替代選擇，不能在同一個既存輸出目錄連跑。
正常輸出包含 `index.json`、`report.json/md`、各群組的 `package.json`、`candidate.bundle`、`review.md`。
resume 每張獨立；train 全清單為一個群組。每個指定 PR 必須恰好出現在 accepted 或 refused，
不能因 artifact 少列而無聲略過。拒絕列保留原錯誤及可取得的衝突 inspection。

`collect` 在容器完全退出後只收指定、有限大小的正常檔，不跟隨 symlink；
publisher 不讀 candidate.bundle 的 objects，也不執行 artifact 指定的指令。
`publish=true` 只在 repo 變數 `L5_PUBLISH_APPROVED=true` 時有效（決策包 5a，目前未准）；
它更新原 PR 分支或建立 `l5/train/<run>-<main前12碼>`，
不建立 PR、不關閉 PR、不合併。新分支同名即拒絕；重跑 attempt 產生不同固定名稱。

## 合流順序及契約

1. 全部身份固定。拒絕 fork、不安全 ref、main 目標、重複 PR／head／目標分支。
2. 檢查疊片。若共用未合入 main 的舊歷史，而另一張最新 head 尚不在本張歷史，
   列 `shared-unmerged-history`；base ref 明確指向另一張時列 `declared-base-advanced`。
   這是圖上的依賴疑點，不宣稱已證明語意回歸；列車必須先列依賴，或人工重新整理後再試。
3. 在固定 main root，用原 `evidence_records.py migrate` 處理複製出的 store。
   不把 PR 上的 `tests/mutate.py` 當成遷移授權；不重新封印收據、不換 execution head、
   不補 count／cost。若有變化，建只修改 `.github/evidence/mutations/`、唯一父為原 head 的 migration commit。
4. `assemble(..., original_heads=...)` 啟用 L5 嚴格模式：普通 Git merge 只要有任何衝突即停，
   包括 refs。無 ours／theirs／union strategy，不在 refs 衝突時挑一邊。
5. 乾淨來源樹加上原工具驗過的不可變證據聯集。每站 parents 是
   `[previous, original_head, prepared_head]` 去重；遷移後仍保留原始成員 head 為**直接**父提交。
6. 每站原 mutation／architecture 裁判、來源 clean、可信工具 hash 與原完整性 gate 照跑。
   stale／unrun 形成誠實重跑清單；survived／invalid／blocked／歧義等原拒絕不放行。
7. 每一站檢查受保護路徑與普通檔模式。resume 相對原 PR head，train 相對固定 main。
   main 自己新帶入的受保護檔也拒絕，沒有可信 main 例外。
8. 獨立 publisher 由原始 heads 重做資料遷移、普通 Git merge、不可變聯集與確定性 commits，
   不呼叫候選 prefix judge；artifact 的 head/tree/parents/target/migration 必須全部一致。
   只有重算物件可傳送 GitHub；API 回傳 blob/tree/commit SHA 不同即停。
9. 發布前後置檢查分開：上傳 objects 不等於更新 refs。更新 ref 前再次比對全部 census/head/main。
   舊 ref 使用 GraphQL `updateRefs`，固定 repository ID、`beforeOid`、`afterOid` 與 `force:false`，
   由伺服器原子比對原 head。即使競態後仍可 fast-forward，舊 head 不符也不能沿用原決定；
   不重抓舊值重試、不降級成 REST PATCH。新列車 POST create，已有名稱不覆寫。
   回覆有 errors、缺失或不能綁定本次 clientMutationId 時記發布未確認。

本次權限補強另固定準備映像 digest、APT 快照及三份 InRelease 雜湊；prepare/publish 各 job 的 `if`
都驗 repository、owner ID、actor、triggering_actor、main ref、event_name、完整 workflow_ref。
版本來源與尚待正式建置的驗收見 [L5-DEPENDENCIES.md](L5-DEPENDENCIES.md)。

原 `assemble()` 未提供 `original_heads` 的呼叫仍維持既有證據聯集契約；
原有 24 條 train 測試保持原斷言。本片只讓新控制器選用更嚴格的模式，不把舊模式描述成 L5 自動合流。

## 報告讀法與重跑清單

| 分類 | 能得出的結論 | 下一步 |
|---|---|---|
| contained-in-main | 固定 head 已是 main 祖先 | 人工確認可關閉，工具不關閉 |
| already-current | 已含固定 main，且無舊 refs | 仍須檢查正式證據及 CI |
| git-clean | 此固定樹普通 Git 乾淨，無本工具已辨識的依賴／範圍阻擋 | 隔離 prepare；成功仍不是合併核可 |
| migrate-first | 有舊 refs，必須先用原工具遷移 | 遷移後重新檢查；尚未執行時標未驗 |
| source-conflict／evidence-conflict | 真 Git 不乾淨 | 看三側 blob 與區塊，人工處理，不自動選邊 |
| dependency-advanced | 最新依賴未被承接或方向尚待確認 | 重整疊片／明示列車順序 |
| protected-change | 自動更新會改受保護路徑 | 人工接續，不繞過守門 |
| blocked | fork、格式、物件或安全前提不足 | 保留原錯誤，不能猜成真衝突或可合併 |

分類可能只顯示最先阻擋原因；`legacy_refs`、`stale_dependencies`、`protected_changes`、`merge.conflicts`
須一起讀。衝突列保留 base／previous／incoming 的 mode 與 blob；文字預覽最多 65,536 bytes，
截斷明示 `text_truncated`，二進位與無合併檔另標。掃描會涵蓋整個文字 blob，
不因前 65,536 bytes 沒有衝突便漏報；各區塊的行號保留完整，區塊摘錄共用另一份 65,536 bytes 額度，
不完整摘錄標 `truncated`。區塊行號是 Git 合併輸出中的行號。
本輪沒有自動手解，所以 `resolved_conflicts=[]`；成員歷史裡是否曾手解另列未驗，不能說歷史從未手解。

每站 `source_trace` 記成員完整 head、所有 merge bases、各成員來源變更路徑、聯集、本站實際變更、
重疊與 absent／extra paths。這是路徑集合追溯，`content_equivalence_proved=false`；
要判斷同檔不同區塊是否完整保留，仍需看實際 diff 和具名測試。

每站 `rerun_plan` 直接採原 judge 的突變 ID、架構 stale 結果；另純讀 JSON 列 native
`pending-ci-census`／缺成本片段及 canvas module／driver 缺成本收據。
legacy canvas 的既有 null cost 不當成新段待量測。未知 schema 列 unknown，不自行猜成本。
正式 registry、receipt freshness、來源閉包、完整 coverage 仍未驗，已有收據不代表可省原 CI。
對應仍是 Native suite measurement、Canvas section measurement、Mutation evidence、Architecture evidence；
不拼不同 run／attempt 的部分結果、不產手寫收據。

## L4 交付後的接續與人工聯集通則

本輪開工只讀到 L4 設計；交付前於 2026-12-01 19:55 UTC 再查，L4 已在
[完整索引 7322665951](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7322665951)
交 T／P。已解碼並核對其 P 原件（60,996 bytes，SHA-256
`2f8a1762c1a67e50d9308ca53d41cb5791e2784bb115f44724baf0c6b8be2ca9`），
以下是對該 diff 的靜態核對；L4 與本片的整合套用、測試及正式收據仍未驗。

L4 合流並保留各片自己的正向 accounting 後，native 七批歷史身分由固定 catalog 推導，
workspace 歷史新增側先過原 timing_profile 再由 current registry 減歷史集合取得；
不再因新 suite 而逐次追加共同排除聯集。R205D expected 取固定封存值及原兩段契約，
framing 的 synthetic 取 strict loader 驗過的 legacyView；不再逐次追加後加段扣除清單。
mutation 歷史範圍取固定 seed，再對完整 current 定義跑原守門。
#526／#533／#512 等原本只為共同排除清單增加的接線，可在接上 L4 時移除；
各片自己的新 suite 身分、count／cost／order 斷言與正式 receipt gate 必須保留。

這只消除上述「新增項目就要手抄共同清單」的耦合；舊分支首次接上 L4 的真 Git 衝突
仍須人工保留兩側，不能宣稱所有衝突已消失。L5 不替換這些夾具；尚未接上 L4 的分支
或其他受支援字面集合仍可用以下人工聯集通則。工具只提案，不自動套用。

對 `*_ADDED_SUITES`、歷史排除／保留 ID 清單及 `R205D_HISTORY_EXACT_LEGACY_COUNTS`，
先把 base 歷史部分與兩側新增部分分開：base 每一項、原值、原順序和其斷言原樣保留；
集合取聯集，同名項只能同值，字典同名異值、刪除歷史項、改歷史 count／cost 都停止人工裁定。
順序是 base → left 新增 → right 尚未出現的新增。兩側新增的 accounting 斷言、
`timing_profile` 核對、receipt gate 必須同時保留；不能只讓總數相加後變綠。

Python helper 只讀 AST，不 import／eval 原碼。接受明示 binding 的字串 set/frozenset、
名稱以 `|` 相接、字串 key 對 str/int 的字典；值區段以外三份 bytes 必須和 base 完全一樣。
重複鍵／項、bool 冒充 int、型別改變、歷史移除／重排、同名異值、內嵌註解、CRLF、
多處同名指定與不支援形狀都拒絕。新增整段宣告或測試有變化時也拒絕，交人工保留兩側，
不自動刪掉「清單以外」的改動。

```sh
python3 -B .github/scripts/l5_union_suggestion.py --base /tmp/base.py --left /tmp/left.py --right /tmp/right.py --binding ADDED_SUITES --binding HISTORY_COUNTS
```

輸出含原三側 SHA-256、每項來源、提案全文 bytes／SHA-256，永遠 `auto_apply:false`、`manual_review_required:true`；
不寫任何檔案、不呼叫 Git、不接進自動 merge。退出碼 0 只表示可供人工審閱的提案，拒絕為 2。
JS 清單沒有在本片假裝解析成 Python；依同通則人工比對並執行原 JS 具名斷言。
#470／#513 現行 preview-length 已改正向保留集的狀態，與舊黑名單事故分開看，不能把修過的程式改回去。

## 驗證與待驗

T 與 P 依索引套用；新增 `.github/scripts` 基建測試，不登錄成產品 native suite／canvas 段。
原有測試／golden／byte pin／時限與正式 gate 不改。T-only 的缺入口紅是 test body 具名 assertion，
不冒充每條守門的個別證明；守門有正反測試及獨立 `0/1/0` 撤回。

```sh
python3 -B .github/scripts/test_evidence_train_l5.py
python3 -B .github/scripts/test_l5_continuation.py
python3 -B .github/scripts/test_l5_permissions_hardening.py
python3 -B .github/scripts/test_l5_union_suggestion.py
python3 -B .github/scripts/test_l5_object_replay.py
python3 -B .github/scripts/test_evidence_train.py
python3 -B .github/scripts/l5_train_withdrawal.py --output /tmp/l5-train-withdrawals
python3 -B .github/scripts/l5_continuation_withdrawal.py --output /tmp/l5-continuation-withdrawals
python3 -B .github/scripts/l5_report_withdrawal.py --output /tmp/l5-report-withdrawals
python3 -B .github/scripts/l5_union_withdrawal.py --output /tmp/l5-union-withdrawals
python3 -B .github/scripts/l5_object_withdrawal.py --output /tmp/l5-object-withdrawals
python3 -B .github/scripts/l5_permissions_withdrawal.py --output /tmp/l5-permissions-withdrawals
```

每個撤回目錄必須新建；driver 保存實際 command、exit、stdout/stderr 與 SHA。
只認指定 assertion；import/setup error、skip、逾時不是合格的具名紅。
完整已跑數字與原始輸出以交付索引為準。真 GitHub runner、Docker 隔離、真 GitHub object/ref API、
environment required reviewers、正式產品 CI／mutation／architecture 重產都未驗。
本機小型 Git、MockGitHub 與 workflow 字串接線測試不代替這些實機結果。

## 與 L1 進件格式的界線

交付前確認 L1 [7323372684](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7323372684)
已定稿 Schema；流水線 T／P 尚未交付。它的 Python／Node 白名單只接受 tests/ 下入口，
且受保護路徑必須拒絕；本片的基建測試與產品位於 .github/scripts／workflows，
不符合該自動進件範圍。本片由雲端 Claude 按完整 SHA 與原件順序套用，附自己的
機器可讀驗證清單；不偽造 L1 相容清單、不擴張 L1 白名單或保護路徑例外。
此為格式與路徑的靜態核對，L1 執行器實跑未驗。

## 來源、必修與關閉對照

| 來源 | 納入／保留 | 沒有做的替換 |
|---|---|---|
| #505／固定 main evidence_train | 擴充 inspect、strict mode、原始 parents、逐站追溯／重跑清單 | 原 integrity／裁判／候選聯集不另造 |
| #532／#533、#508 7317738153／7319340766 | 作先遷移、分站驗證、手動衝突與收據接續案例 | 不搬任何產品提交，不以本工具取代產品列車 |
| #386 7239418736 | 疊片／順序問題納入圖上檢查 | 不把文字建議當固定 head 的合流證據 |
| L4 7322665951（P 原件已解碼靜態核對） | 接上 L4 後移除其已取代的共同排除清單接線；保留各片正向 accounting | 未套用 L4，不宣稱兩包整合已驗；舊分支真衝突仍人工解 |

| 本片需求／自查必修 | 解法 |
|---|---|
| 先遷移、普通 Git 乾淨才可自動 | migration_commits + 原 assemble 的 original_heads strict mode |
| 原始 head 直接父、逐站不能被末站背書 | 確定性 parents、各站原 judge、逐站 trace/rerun_plan |
| report 複製巨大歷史、單張錯誤隱藏其他列 | 只報告借用來源 object bytes，逐列 preflight／拒絕；本機 mtime 副作用明示 |
| 大檔尾端的衝突區塊漏報、已含 main 掩蓋上游前進 | 掃完整 blob 行號再截摘錄；最新 main 與疊片疑點分開判定 |
| artifact 少列目標或混合拒絕卻報全成功 | accepted/refused 完整互斥覆蓋；回報原拒絕、partial、unknown |
| 寫權杖與候選程式相遇 | 容器 prepare／獨立 publisher、原始輸入重播，不使用候選 bundle |
| 既有守門可能被改鬆 | 原 24 條 train 測試不動；逐 guard 正反與具名撤回 |

L5 本身不取代產品 PR，故它落地的自動關閉清單為空。
實況盤點對 #483／#488 等退片與列車成員的關閉建議附在交付，不在 workflow 執行。

## 拒絕條件與實際位置

以下位置由本片 P 的真實檔案產生；測試欄是可重跑的 test method。正式 gates 全部保留，本表不授權跳過它們。

| 拒絕／須保留的情形 | 實際位置 | 對應測試 |
|---|---|---|
| 非 owner、他人 rerun、錯 repo／workflow／main 身分 | [l5_continuation.py:533](l5_continuation.py#L533) | [test_l5_continuation.py:136](test_l5_continuation.py#L136) `test_owner_and_rerun_actor_are_both_required` |
| fork／外部 repo | [l5_continuation.py:283](l5_continuation.py#L283) | [test_l5_continuation.py:147](test_l5_continuation.py#L147) `test_fork_is_rejected_before_assembly` |
| main／不安全 branch | [l5_continuation.py:51](l5_continuation.py#L51) | [test_l5_continuation.py:154](test_l5_continuation.py#L154) `test_main_and_unsafe_branch_names_are_rejected` |
| 受保護路徑改動，含 main 新帶入的版本 | [l5_continuation.py:302](l5_continuation.py#L302) | [test_l5_continuation.py:105](test_l5_continuation.py#L105) `test_changed_protected_main_file_blocks_resume` |
| 既有分支非 fast-forward | [l5_continuation.py:520](l5_continuation.py#L520) | [test_l5_continuation.py:162](test_l5_continuation.py#L162) `test_resume_api_explicitly_disables_force` |
| 新列車分支已存在 | [l5_continuation.py:517](l5_continuation.py#L517) | [test_l5_continuation.py:171](test_l5_continuation.py#L171) `test_train_uses_create_only_and_existing_ref_rejects` |
| 依賴已前進／共用未合入歷史未處理 | [l5_continuation.py:294](l5_continuation.py#L294) | [test_l5_continuation.py:520](test_l5_continuation.py#L520) `test_current_main_does_not_hide_advanced_base_pr` |
| 已含 main 卻漏報上游前進 | [l5_continuation.py:232](l5_continuation.py#L232) | [test_l5_continuation.py:520](test_l5_continuation.py#L520) `test_current_main_does_not_hide_advanced_base_pr` |
| snapshot 的 head／main／全部 open census 漂移 | [l5_continuation.py:452](l5_continuation.py#L452) | [test_l5_continuation.py:193](test_l5_continuation.py#L193) `test_main_head_and_complete_census_drift_reject` |
| object 上傳後才發生漂移 | [l5_continuation.py:623](l5_continuation.py#L623) | [test_l5_continuation.py:451](test_l5_continuation.py#L451) `test_movement_after_object_upload_still_prevents_ref_update` |
| artifact 偽造 head／tree／parents／target／migration | [l5_continuation.py:465](l5_continuation.py#L465) | [test_l5_continuation.py:230](test_l5_continuation.py#L230) `test_artifact_forged_tree_head_parents_or_target_reject` |
| artifact 假稱合併核可 | [l5_continuation.py:473](l5_continuation.py#L473) | [test_l5_continuation.py:246](test_l5_continuation.py#L246) `test_artifact_cannot_claim_merge_approval` |
| accepted/refused 少列、重複或交集 | [l5_continuation.py:574](l5_continuation.py#L574) | [test_l5_continuation.py:358](test_l5_continuation.py#L358) `test_empty_index_cannot_silently_omit_selected_prs` |
| 拒絕列型別／群組／欄位錯誤 | [l5_continuation.py:570](l5_continuation.py#L570) | [test_l5_continuation.py:402](test_l5_continuation.py#L402) `test_index_refusals_reject_wrong_groups_types_and_overlap` |
| 全拒／混合拒絕仍報整體成功 | [l5_continuation.py:638](l5_continuation.py#L638) | [test_l5_continuation.py:379](test_l5_continuation.py#L379) `test_mixed_publication_keeps_refusal_and_partial_status` |
| 格式錯誤丟失先前部分成功紀錄 | [l5_continuation.py:470](l5_continuation.py#L470) | [test_l5_continuation.py:271](test_l5_continuation.py#L271) `test_malformed_prefix_preserves_prior_publication_and_unattempted_groups` |
| 網路或 API 結果不明冒稱零發布 | [l5_continuation.py:524](l5_continuation.py#L524) | [test_l5_continuation.py:183](test_l5_continuation.py#L183) `test_publication_network_loss_is_unknown` |
| API object 型別錯誤冒稱確定結果 | [l5_continuation.py:527](l5_continuation.py#L527) | [test_l5_continuation.py:309](test_l5_continuation.py#L309) `test_malformed_publication_response_has_unknown_outcome` |
| 收集 symlink／越界檔案 | [l5_continuation.py:588](l5_continuation.py#L588) | [test_l5_continuation.py:324](test_l5_continuation.py#L324) `test_symlink_collection_refuses_before_output_exists` |
| PR 選取注入、布林、重複 | [l5_continuation.py:80](l5_continuation.py#L80) | [test_l5_continuation.py:213](test_l5_continuation.py#L213) `test_selected_parameters_reject_injection_boolean_duplicates` |
| snapshot 非完整 SHA／非整數 PR 身分 | [l5_continuation.py:60](l5_continuation.py#L60) | [test_l5_continuation.py:223](test_l5_continuation.py#L223) `test_snapshot_boolean_pr_number_is_rejected` |
| 重播子程序繼承權杖／外部 Python path | [l5_continuation.py:37](l5_continuation.py#L37) | [test_l5_continuation.py:343](test_l5_continuation.py#L343) `test_without_credentials_restores_parent_only_after_exit` |
| 報告複製／改寫來源物件 bytes | [l5_continuation.py:194](l5_continuation.py#L194) | [test_l5_continuation.py:486](test_l5_continuation.py#L486) `test_report_borrows_objects_without_fetching_or_changing_source` |
| 單張不支援隱藏其餘報告 | [l5_continuation.py:224](l5_continuation.py#L224) | [test_l5_continuation.py:502](test_l5_continuation.py#L502) `test_one_unsupported_pr_does_not_hide_other_report_rows` |
| L5 任何 Git 衝突，包括 refs 選邊 | [evidence_train.py:693](evidence_train.py#L693) | [test_evidence_train_l5.py:336](test_evidence_train_l5.py#L336) `test_strict_mode_refuses_even_evidence_only_git_conflict` |
| 普通來源衝突仍產候選 | [evidence_train.py:489](evidence_train.py#L489) | [test_evidence_train_l5.py:113](test_evidence_train_l5.py#L113) `test_source_conflict_still_publishes_nothing` |
| 自訂 merge=union／filter／encoding | [evidence_train.py:166](evidence_train.py#L166) | [test_evidence_train_l5.py:130](test_evidence_train_l5.py#L130) `test_custom_union_attribute_is_rejected` |
| 遷移夾帶非 mutation-store 變更 | [evidence_train.py:667](evidence_train.py#L667) | [test_evidence_train_l5.py:302](test_evidence_train_l5.py#L302) `test_migration_commit_cannot_change_source` |
| 遷移不是原 head 的單親直接 child | [evidence_train.py:662](evidence_train.py#L662) | [test_evidence_train_l5.py:315](test_evidence_train_l5.py#L315) `test_migration_commit_must_have_original_as_only_direct_parent` |
| 遷移後丟掉原成員直接父提交 | [evidence_train.py:705](evidence_train.py#L705) | [test_evidence_train_l5.py:281](test_evidence_train_l5.py#L281) `test_migrated_heads_keep_original_as_direct_merge_parent` |
| 大檔尾端衝突漏區塊／行號 | [evidence_train.py:356](evidence_train.py#L356) | [test_evidence_train_l5.py:83](test_evidence_train_l5.py#L83) `test_conflict_after_preview_limit_still_reports_its_hunk` |
| survived／invalid／blocked／歧義候選 | [evidence_train.py:523](evidence_train.py#L523) | [test_evidence_train.py:375](test_evidence_train.py#L375) `test_bad_candidate_is_not_hidden_by_green` |
| 末站收據替前站背書／錯 head/tree 綁定 | [evidence_train.py:500](evidence_train.py#L500) | [test_evidence_train.py:216](test_evidence_train.py#L216) `test_prefix_cannot_borrow_terminal_receipt` |
| adapter 執行中改來源／增 ignored inputs | [evidence_train.py:234](evidence_train.py#L234) | [test_evidence_train.py:461](test_evidence_train.py#L461) `test_adapter_cannot_add_ignored_source_inputs` |
| symlink／gitlink／路徑大小寫碰撞 | [evidence_train.py:144](evidence_train.py#L144) | [test_evidence_train.py:449](test_evidence_train.py#L449) `test_merged_prefix_tree_rejects_cross_pr_case_collision` |
| 不可變證據同址異 bytes | [evidence_train.py:270](evidence_train.py#L270) | [test_evidence_train.py:394](test_evidence_train.py#L394) `test_immutable_union_compares_original_bytes` |
| blob API 的回傳 SHA 不同 | [l5_continuation.py:496](l5_continuation.py#L496) | [test_l5_object_replay.py:202](test_l5_object_replay.py#L202) `test_wrong_blob_sha_refuses_without_ref_update` |
| tree API 的回傳 SHA 不同 | [l5_continuation.py:503](l5_continuation.py#L503) | [test_l5_object_replay.py:206](test_l5_object_replay.py#L206) `test_wrong_tree_sha_refuses_without_ref_update` |
| commit API 的回傳 SHA 不同 | [l5_continuation.py:509](l5_continuation.py#L509) | [test_l5_object_replay.py:210](test_l5_object_replay.py#L210) `test_wrong_commit_sha_refuses_without_ref_update` |
| 聯集刪歷史項／吞任一側 | [l5_union_suggestion.py:124](l5_union_suggestion.py#L124) | [test_l5_union_suggestion.py:82](test_l5_union_suggestion.py#L82) `test_removal_from_either_side_blocks` |
| 聯集改歷史 count／同名異值 | [l5_union_suggestion.py:141](l5_union_suggestion.py#L141) | [test_l5_union_suggestion.py:96](test_l5_union_suggestion.py#L96) `test_changed_historical_value_blocks` |
| 聯集清單外的斷言被改 | [l5_union_suggestion.py:188](l5_union_suggestion.py#L188) | [test_l5_union_suggestion.py:110](test_l5_union_suggestion.py#L110) `test_changed_assertion_blocks_even_with_valid_additions` |
| 聯集重複鍵／項 | [l5_union_suggestion.py:36](l5_union_suggestion.py#L36) | [test_l5_union_suggestion.py:136](test_l5_union_suggestion.py#L136) `test_duplicate_mapping_keys_block` |
| 聯集吞內嵌註解 | [l5_union_suggestion.py:108](l5_union_suggestion.py#L108) | [test_l5_union_suggestion.py:129](test_l5_union_suggestion.py#L129) `test_comments_are_not_dropped` |
| 聯集自動套用／執行來源碼 | [l5_union_suggestion.py:177](l5_union_suggestion.py#L177) | [test_l5_union_suggestion.py:186](test_l5_union_suggestion.py#L186) `test_cli_does_not_change_any_input_and_emits_only_manual_proposal` |
| 未另准就啟動 publish 寫入工作 | `l5-continuation.yml:133` | [test_l5_permissions_hardening.py:96](test_l5_permissions_hardening.py#L96) `test_publish_stays_off_until_repository_variable_explicitly_approves` |
| 未另准就跑 resume／train 準備 | `l5-continuation.yml:30` | [test_l5_permissions_hardening.py:122](test_l5_permissions_hardening.py#L122) `test_resume_and_train_prepare_stay_off_until_publish_is_approved` |
| 無網路／非 root／唯讀隔離接線被移除 | `l5-continuation.yml:86` | [test_l5_continuation.py:542](test_l5_continuation.py#L542)；只驗接線，runner 未驗 |

