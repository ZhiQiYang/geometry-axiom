# 登錄與證據採入程序、權限與拒絕邊界

2026-12-02 權限補強：基底 PR #544 `d38eaa901748b81ba47ed849d533cb46356d9693`。
白話核可頁見 [L2-PERMISSIONS.md](../.github/scripts/L2-PERMISSIONS.md)。本次修訂程序隔離、
量測控制來源與一般手動 registry 相容規則；其餘行號及舊測試數屬原交付版本索引，
不能冒充本次實跑。最終檔案、命令與原始輸出以本次 T／P／D 交付 manifest 為準。
**權限設計已核可（2026-12-05，決策包 5b：選 A 並套 8 項上限；紀錄見[決策佇列.md「2026-12-05 決策包 14 題」](https://github.com/ZhiQiYang/geometry-axiom/blob/9c1c5643fe907e4a7c9e0ff8fe00d5443a43b744/%E6%B1%BA%E7%AD%96%E4%BD%87%E5%88%97.md?plain=1#L41-L49)第 5b 題與 L2-PERMISSIONS.md「核可紀錄」）；合併前的驗收條件仍未完成，不得合併。**

對應 issue #536 工作包 L2。程序盤點基底：43d7e01f98515d894cbd3a539391efcb0cc51e7c。
本文件的既有行號均指此基底；實作接線與具名裁判另見交付索引。
本工具不決定 PR 可合併，不取代原 native、browser、canvas complete coverage、成本／slot、獨立終審。

## 1. 不變的資料來源與發布界線

只有通過來源核對、獲准採入的量測，才保證對應任務開始時由 GitHub API 固定的完整 PR head SHA；已啟動的 run 仍有 §5.3 所列 branch dispatch 競態。
先保存 PR 號、head repo、head branch、head SHA、base SHA、workflow 來源 main SHA、run ID 與 attempt。
量測命令自行取得 git HEAD；execution.head、sourceHead、head 不由協調器改寫。
收據的雜湊證明原件完整性，並不是原系統不存在的官方數位簽章。

先在乾淨、固定 head 的 checkout 產生所有原件；全部驗收完成後，才在另一份 staging checkout 採入。
任何量測、來源身分、完整性、原裁判或採入後守門失敗，都只能留下診斷 artifact，不推分支。
推送是發布點；發布後的 CI 觸發、留言或網路回應失敗必須另報「已推送／推送狀態未確認」，不能寫成零推送。
不自動合併、不 rebase、不 force push、不修改 main，不用 ours／theirs 解證據衝突。

## 2. 四種現行正式程序

### 2.1 Native suite measurement

來源：.github/workflows/native-suite-measure.yml、tests/native_registry.py。
擁有者在目標分支觸發 Native suite measurement，輸入精確登錄的 suite 名稱。
workflow 使用 contents:read、checkout persist-credentials:false、Node 24，job 時限沿用 35 分鐘。

~~~sh
ulimit -s 16384
python3 -B tests/run_all.py --build --measure-suite "$MEASURE_SUITE" --report "$RUNNER_TEMP/native-suite-measure/report.json"
~~~

artifact 名稱 native-suite-measurement，內容是 report.json 與原 suite logs/，保留 14 天。
單一 suite 的量測不是六片 native 完整驗收；不得將量測結果改標為 acceptance。

精確匯入命令：

~~~sh
python3 -B tests/native_registry.py --import-suite "$SUITE" --run-id "$RUN_ID" --job-id "$JOB_ID" --artifact-id "$ARTIFACT_ID" --member report.json --planning-upper-ms "$UPPER_MS" --out "$NATIVE_STAGE"
~~~

NATIVE_STAGE 是 repo 外的全新暫存目錄。保留工具產出的原件，依相同相對路徑採入：

- tests/registry-evidence/native/<sha256>.json：原 API JSON 與原 ZIP 的 base64。
- tests/native-costs.d/<key>.json：原工具算出的成本記錄。
- tests/suites.d/<key>.json：只有原宣告是 pending 時，才由原工具補量測計數。

count、cost、report 與收據不得手寫。planning-upper-ms 是排程規劃上界，不是實測耗時；它仍必須由真 report 的 seconds 推導，並保留推導方式。
原工具在 native_registry.py:941–944 強制 seconds*1000 < upper < 1200000；自動化算出的值若超過原上限，必須拒絕，不能截頂或提高上限。
自動化不得藉此把 historical-* 成本全面改成 ci-report；native_registry.py:1170 的歷史集合守門維持。

採入前核對：API run、job、artifact 的 repo／workflow／head／run/attempt 身分；run 與 job 都完成且成功；report 的 exit_code 與錯誤列確實全綠。
native_registry.py:897–915 核身分與非 acceptance／attempt；協調器須補足 run/job conclusion 的成功要求，不能因 artifact 存在就採入失敗 run。
採入後重新跑原 native registry 守門；單一量測成功不免除 native complete coverage。

### 2.2 Canvas section measurement

來源：.github/workflows/canvas-section-measure.yml、.github/scripts/canvas_section_measure.py、geometry-web/canvas_registry.js。
擁有者在目標分支觸發 Canvas section measurement，輸入精確宣告的 section ID。
既有量測 job 的 35 分鐘上限、Chromium 真執行、Node 24 與字型安裝維持。
原 workflow 先 npm run build，啟動 start_local.py，使用 runtime_version.py --probe 驗證服務，再執行：

~~~sh
python3 -B .github/scripts/canvas_section_measure.py --section "$SECTION_ID" --out "$RUNNER_TEMP/canvas-section-measure"
~~~

artifact 名稱 canvas-section-<ID>，保存 manifest、stdout、stderr、runtime 原件，保留 14 天。
量測是 capture，acceptance 仍為 false；真段落失敗不許匯入成成本綠燈。

精確既有匯入命令：

~~~sh
node geometry-web/canvas_registry.js import-cost --id "$SECTION_ID" --artifact-id "$ARTIFACT_ID" --artifact "$ARTIFACT_ZIP"
~~~

原工具採入路徑：

- geometry-web/canvas-registry/costs/<ID>/<ARTIFACT_ID>/artifact.zip。
- 同目錄 receipt.json。
- geometry-web/cdp_sections.d/<ID>.json 中由工具導入的正式成本參照。

canvas_registry.js:1184–1188 核對官方 artifact digest；1216–1225 核 workflow path、completed/success、head 與 workflow_dispatch，並要求 execution 真的是該 head。
不得改 execution.head、count、elapsed time 或接受別的 workflow 自製 ZIP。
採入後仍跑正式 registry／slot／coverage 守門。

多段同時待量測時，逐筆 import-cost 的末尾正式 load 可能因其他段仍 pending 而拒絕。
L2 的批次接線必須先把所有原件與原 import 判準都驗過，再一次發布，最後跑完全相同的正式 load；不能略過缺成本檢查，不能把前一筆留下的部分檔案當整批成功。
重跑與 stale 成本更新亦須以既有來源指紋判定，不能藉「只跑待量測」略過過期的正式成本。

L2 在原工具新增以下批次入口；兩者都接受明確的實際目標 checkout，不把工具所在目錄冒充被測 head：

~~~sh
node "$TRUSTED/geometry-web/canvas_registry.js" measurement-plan --root "$TARGET"
node "$TRUSTED/geometry-web/canvas_registry.js" import-costs --root "$TARGET" --manifest "$IMPORT_MANIFEST"
~~~

measurement-plan 回傳 geometry-canvas-measurement-plan/1、ids、sections（reason 為 pending 或 stale-source），acceptance:false。
IMPORT_MANIFEST 是 JSON 陣列，每筆包含 id、數字 artifactId、絕對路徑 artifactFile；只是列原件來源，不填 count 或 cost。
每段可有自己獨立的完整成功量測 run，但每段原件必須都對本次 TARGET 真實 head；同一段不得混不同 run 的部分原件。
原正式 load 不讀量測放行旗標；量測入口的例外僅為採集 pending／來源過期段落，採入後仍通過原正式 load。

### 2.3 Mutation evidence

來源：.github/workflows/mutation-evidence.yml、.github/scripts/mutation_evidence.py、.github/scripts/evidence_records.py、tests/MUTATION-EVIDENCE.md。
現有 workflow 先驗架構，再分派完整 core 4 片與 bridge 3 片；contents:read，所有 checkout 均指定真正 head，無持久憑證。
原 plan 5 分鐘、每片 execute 45 分鐘、完整 verify 10 分鐘與 max-parallel:4 均不變。

~~~sh
python3 .github/scripts/mutation_evidence.py plan
python3 .github/scripts/mutation_evidence.py run --shard "$SHARD" --out "$RUNNER_TEMP/mutation-evidence"
python3 .github/scripts/mutation_evidence.py verify --artifacts "$RUNNER_TEMP/mutation-download" --out "$RUNNER_TEMP/mutation-verified"
~~~

每片 artifact mutation-shard-<SHARD> 包含 manifest.json、mutants_results.json、cache.tar.gz、execution.log。
verify 要求 plan 與全部 execute jobs 都成功，下載完整七片，核對原 binary bytes 與原全表 strict，才產生 mutation-complete-evidence：

~~~text
mutants_results.json
summary.json
~~~

所有原 artifacts 保留 30 天。任何一片失敗、少片、重片、未知 ID、錯 head/tool/supervisor 或 binary/raw hash 不符，都拒絕。

採入與後驗：

~~~sh
python3 -B .github/scripts/evidence_records.py adopt --root . --artifact-dir "$MUTATION_COMPLETE"
python3 -B .github/scripts/evidence_records.py check --root .
~~~

需要原固定路徑裁判時，另在可拋棄的驗證 checkout 跑：

~~~sh
python3 -B .github/scripts/evidence_records.py materialize --root .
python3 tests/mutate.py --check
~~~

materialize 產生的 tests/mutants_results.json 是測試視圖，不得提交；Git 內原歷史 seed bytes 必須保持。
正式採入只保存 .github/evidence/mutations/ 的原 objects、origins、ledgers、candidates 與工具產生的 selectors。

evidence_records.py:377–424 要求完整 summary、全綠 counts、binary_bytes_verified、strict_exit0、七片當前 assignment，以及唯一 run/attempt；不同 run 或 attempt 的部分結果不能拼成完整結果。
428–435 維持 record.execution.head/tool/platform 與其原 summary 一致。
706–723 在考慮保留任何舊綠筆之前，先驗整份 incoming ledger 的 bytes、ID、完整 strict 與 counts。
731–742 只換 stale/unrun，保留 current fresh；current survived/invalid/blocked 不可被新綠靜默取代。
743–770 在全部驗證成功後才發布；保留原 summary、ledger 與 execution，不重封歷史收據。

原 adopt 允許輸入相同的歷史收據，並不強制 origin_head 等於採入 checkout HEAD。
L2 的本次新量測須另外把 incoming head/run/attempt 綁到任務固定的真實執行；這是協調檢查，不是修改原收據。
採入回報的 binary_bytes_reverified:false 不得改寫成 true；原 run 驗過 binary 和這次只驗 freshness 是兩件事。

### 2.4 Architecture evidence

來源：.github/workflows/architecture-evidence.yml、.github/scripts/architecture_evidence.py、.github/scripts/evidence_architecture.py。
workflow_dispatch、contents:read、15 分鐘、checkout 真正 github.sha、無持久憑證。
先跑 test_evidence_architecture.py，再執行原三命令的生成器與原打包器：

~~~sh
python3 -B .github/scripts/architecture_evidence.py --out "$RUNNER_TEMP/architecture-original"
python3 -B .github/scripts/evidence_architecture.py import --root . --artifact "$RUNNER_TEMP/architecture-original" --store "$RUNNER_TEMP/architecture-repo-evidence"
~~~

architecture-original-evidence 包含九個原件：

~~~text
product-architecture-receipt.json
product-architecture-scan.json
PRODUCT-ARCHITECTURE.md
architecture-cli.stdout
architecture-cli.stderr
architecture-unit.stdout
architecture-unit.stderr
architecture-product.stdout
architecture-product.stderr
~~~

architecture-repo-evidence 在 <inputKey>/<receiptSHA256>/ 下保存上述原件與 bundle.json，保留 30 天。
採入端只逐 byte 複製完整已備妥 bundle 到 .github/evidence/architecture/；同一路徑 bytes 不同就拒絕，然後：

~~~sh
python3 -B .github/scripts/evidence_architecture.py check --root .
~~~

import 必須在乾淨的原執行 checkout 上完成：329–343 要求原 sourceHead==git HEAD、受審查 generator 版本與 tracked source。
所以須先在固定 head 生成並 import/package，再往 staging 匯入 native/canvas；不能把已 dirty 的 staging 冒稱原執行 head。
複製 prepared bundle 後的 check 不要求 clean，但會對 staging 的真實來源重新算完整 closure。

224–294 的原裁判要求恰好九原件、精確欄位、complete、正 run/attempt、完整當前 inputs、原三命令 exit0、非零 unittest／零 skip、stdout/stderr hash、零 diagnostics，scan 必須就是原 CLI stdout。
308–320 再驗 immutable bundle path、envelope、bytes、原 execution origin；374–388 檢查全部相同 input key 候選，壞候選不能被綠候選遮住，同 inputs 的結果歧義會拒絕。
三份固定歷史 architecture 衍生檔同時驗 worktree 與 HEAD bytes，不能覆寫或改 pin。

## 3. 需要重跑的判定與順序

### Mutation

~~~sh
python3 -B .github/scripts/evidence_records.py plan --root .
~~~

CLI exit0 表示規劃成功，不代表 freshness 全綠。
必須驗 schema、integrity_ok、固定 head/tree、strict_exit、current_ids／records coverage、rerun_ids 與 blocking_ids 一致。
blocking_ids 非空或 provenance／候選完整性錯誤直接拒絕；只將 stale/unrun 列為待重跑。
沒有 rerun 且 strict_exit0 才略過；有任何 rerun 就完整重跑原七片，不能局部重跑後拼全表。

### Architecture

check exit0 且 ok:true 才略過。
只有原錯誤碼 STALE 可作為重跑規劃；FROZEN_BASELINE、INVENTORY、RAW_HASH、CONTRADICTORY 等不是普通過期，不得重跑新綠遮蔽。

### 全部採入順序

1. 在固定乾淨 head 分別生成量測原件；architecture 先在同一乾淨 head package。
2. 所有預期 jobs 與 artifacts 均成功，API 身分與原件吻合，才能進 staging。
3. staging 以原工具匯入全部 native/canvas，必要時先工具化 migrate mutation store，再原工具 adopt mutation、複製 architecture bundles。
4. 重新跑原 registry checks、evidence_records check、evidence_architecture check；所有生成檔需落在由計畫推導的精確允許清單。
5. 產生一個固定原 head 的直接子提交。發布前重新讀 PR 的 open/head repo/branch/SHA/base；任一改變就拒絕。
6. 非 force 發布後確認遠端身分，再觸發正式 CI，並在 PR 回報來源 run、採入 SHA 與原始輸出連結。

evidence_records adopt/check 和 architecture check 本身沒有 clean 限制，原生成及 architecture import 有。
純 registry count/cost/receipt JSON 不在 bridge oracle 的 tests/*.py、tests/*.c 與 scene 集合內；這個靜態觀察不能代替第 4 步原裁判。
全部執行應用獨立 checkout，禁止兩個量測同時改同一工作樹，避免 test output 互相污染。

## 4. #505：先 migrate，再 merge main

細節以 .github/scripts/EVIDENCE-CANDIDATES.md 為準。
v1 PR refs 已有採入更新時，先合併 v2 main 會衝突；保留 v1 ref 與 main candidates 混存會觸發 Y5_IN_FLIGHT_MIGRATION_ORDER，挑 main selector 則會遺失 PR 原收據。
正確既有順序：在 PR 原分支用 main 版 evidence_records.py migrate，提交原件保存的遷移後，再 merge main。

L2 不做 merge/rebase。可在原 head staging 以原工具 migrate，與本次採入形成一筆子提交；遇到已混壞的先 merge 狀態就拒絕，交接原錯誤訊息。
遷移只換容器，輸出 freshness_recertified:false；不改 execution schema、不重新 seal、不以 metadata 遷移宣稱重跑。
不允許刪除或改寫 base 已有的 candidates；既有 evidence_candidate_monotonic.py 守門不變。

## 5. 權限與攻擊面（2026-12-05 已核可，見 5.6）

這是將既有人工步驟自動化的權限設計，不是啟用新權限的批准。

### 5.1 入口與同一 PR 併發

目前實作 `.github/workflows/evidence-adopt.yml` 只提供 workflow_dispatch，輸入 pr_number。
只有擁有者 ZhiQiYang 可觸發及重跑，actor 與 triggering_actor 都要驗；每個 job 另核本 repo、main ref、完整 workflow_ref 與事件。
PR 必須開啟，head/base repo ID 與本 repo 相同且非 fork，base 必須是 main，head branch 不得是 main。
可信程式固定在這次 dispatch 的 github.sha，不隨 job 開始時間改取更新的 main。

擁有者啟動一次後，規劃、必要量測、整批採入、正式 CI 排程與留言接續自動執行。
本片沒有 PR push 或留言自動入口；不能宣稱任意 PR 推上去即全程無人工開始。
同 PR 使用 `evidence-adopt-pr-<pr_number>`，cancel-in-progress:false，不取消正在執行的同組總控。
GitHub concurrency 預設仍只保留一筆 pending，新請求可能取代原 pending；本片沒有另設佇列服務或承諾每次重複請求都會執行。
採入 workflow 不監聽自己的 push，避免循環觸發。[官方 concurrency 語意](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)。

### 5.2 每個 job 的實際權限

頂層 permissions:{}。以下是 job 級權限，不能誤寫成只有某一個 shell step 才取得權限。
所有 checkout 都 persist-credentials:false；寫入 job 只 checkout 可信 main，不 checkout 或執行 PR 程式。

| job | 權限 | 執行與最壞情況 |
|---|---|---|
| prepare | contents:read、actions:read、pull-requests:read | API 核入口與 PR，凍結 context；不執行 PR 程式。 |
| plan | contents:read、actions:read、pull-requests:read | 可信主機程式先驗來源；整段規劃進無憑證、無外網、非 root 容器，PR 只能影響私有副本及受限資源。 |
| dispatch | contents:read、actions:write、pull-requests:read | main helper 驗 YAML、實際量測控制腳本及受信依賴，再呼叫四種原量測流程；不執行 PR 程式。 |
| stage | contents:read、actions:read、pull-requests:read | 整段原 importer／裁判在隔離容器內執行；取得唯讀 API 快照與原始 artifact，未取得 job token 或宿主控制檔。 |
| publish（Publish adopted evidence） | contents:write、actions:read、pull-requests:read | main helper 僅把 candidate 當資料；重核原件與精確允許路徑，以 beforeOid、force:false 原子更新一個直接子提交。 |
| dispatch-ci | contents:read、actions:write、pull-requests:read | main helper 重新核已採入 head，僅 dispatch 原 integration workflow 的 main 入口。 |
| report | contents:read、actions:read、issues:write | main helper 以 issue comments API 在指定 PR 回報；不執行 PR 程式。 |

四個既有量測 workflow 維持原 contents:read 與原時限，沒有取得總控的 actions:write／contents:write／issues:write。
它們本來就會執行 PR 測試與 build；這不是無 token 沙箱，不能隱瞞唯讀 GITHUB_TOKEN 與 artifact runtime 能力。
integration 頂層為 contents／actions／pull-requests:read；main dispatch 執行候選程式的每個 run step 都經固定 main 的隔離 shell。
每步由宿主重驗身分與實際合流 parents；PR 僅看到私有工作樹、Git metadata、暫存與 readonly API inputs。
字型由宿主的固定 main 安裝區塊準備，dispatch 不執行 PR 的本地 action；原 8 分鐘安裝時限不變。
Evidence adoption 與 Geometry integration 均設 `cache-mode: none`，子程式環境採允許清單，不繼承 GitHub／Actions 憑證。
容器固定映像 digest、非 root、no-new-privileges、cap-drop ALL、network none、readonly 根目錄及資源上限；
不掛宿主 home、行程或 Docker socket。候選 stdout/stderr 保存成資料，不能直接成為 Actions 指令。
scope 只接受精確 `browser=true`；artifact 僅收原允許路徑的有限大小普通檔，且容器確認移除後才收集。

禁止發布改動 .github/workflows、.github/actions、.github/prompts、.github/scripts、任何 公理層.md。
.github/evidence/ 可有經原工具產生的 evidence，不能因此放行整個 .github/。
native/canvas 的允許範圍同樣必須由本次 suite／section 計畫推導，不是任意 tests/ 或 geometry-web/ 寫入。
全程不帶 OpenAI 等外部 API key、不新增 PAT 或另建 GitHub App 私鑰；使用 GitHub 每個 job 自動核發的短效 GITHUB_TOKEN。

原 evidence_records.py 會 import 目標 checkout 的 tests/mutate.py 等（284–324），evidence_architecture.py 會 import 目標 scanner（154–169）；因此「入口取自 main」不足以讓 adapter 在 writer job 安全。
需要原工具作實質驗證時，一律連同間接載入的 PR 程式放入上述隔離環境；唯讀 job 本身不足以隔離 token、sudo 與 main cache。
writer 使用可信的資料式輸入驗證，拒絕 symlink/gitlink／路徑穿越／大小寫撞名／受保護路徑與不符原 head 的內容。
沿用 openai-worker 的可信入口、執行與寫入分離、固定範圍及發布前再驗，但 L2 不含模型、不帶模型金鑰，且不建立新產品分支／PR。

下列 5.3–5.6 說明 artifact 來源、CI 的實際歸屬、取消後的不確定狀態與權限核可（已核可 A）。

### 5.3 每次 dispatch 與 artifact 的來源驗證

規劃前、每次 dispatch 前及接收原件時，除比較四個 YAML 與字型 action，也比較實際量測控制腳本及其受信 Python／JavaScript 依賴閉包。
Git tree 的 mode／type／blob 必須吻合固定 trusted_sha；新增能遮蔽原 import 的模組、套件、bytecode、native extension 或啟動鉤子也拒絕。
`.github/scripts` 與 actions 目錄受完整樹比對；可信 blob 本身重算 Git SHA，不把 API 欄位當成 bytes 已核過。
只快取當次 API 物件中相同 immutable SHA pair 的成功結果；現行 PR／ref 身分每次重讀，Recorder 必須另存足夠快照供原裁判重驗。
受測產品與個別測試仍可改動，這不是「每份測試內容都誠實」的證明；量測控制工具若要改動，先走獨立審查並進可信 main。
全部 tasks 先通過同一份 plan contract，再逐筆觸發；不會先啟動前幾筆才發現後面有重複、未知種類或非法名稱。
plan contract 另設單次上限 8 項（`evidence_adopt.py` 的 `MAX_PLAN_TASKS`）：任務數超過 8 項 → `L2_PLAN_TASKS` 整批拒絕，一筆都不派發，改走人工流程（決策包 5b；與 `L2-PERMISSIONS.md` 一致）。

**尚未消除的權限競態：** 原 producer 接收的是 PR branch ref，並非不可移動的執行 ref。
若分支恰在 preflight 後、GitHub 解析 dispatch 前前進，稍後的 run head 驗證能拒絕採入，卻不能阻止新 head 的 workflow 先開始執行。
因此本片只能證明「接受的原件來自核過的 head」，不能把這個檢查宣稱為「任何競態下都不會執行變更後的 PR workflow」。
若新 head 也改變了 workflow 權限，單靠事後拒絕結果不足以保障執行權限；此限制已在 2026-12-05 核可時告知（決策包 5b；見 L2-PERMISSIONS.md「核可紀錄」）；核可不代表已排除，不能當作已排除的攻擊面。
這是目前擁有者手動 dispatch 同一可移動分支也存在的 GitHub 執行範圍；本片沿用原四個 workflow，沒有新增能鎖住遠端 ref 的保護機制。
這兩件事分開看：接受這個既有分支執行範圍，是擁有者 2026-12-05 核可 A 時一併接受的已告知限制（決策包 5b）；「總控帶寫權限的 jobs 絕不執行 PR 程式」不靠核可，由 job 分離保障。

每次 POST 前記下同 workflow／branch／workflow_dispatch 的既有 run IDs。
REST API 固定 2022-11-28，POST 加 `return_run_details:true`，必須得到官方直接回傳的 workflow_run_id。
隨後 API 列表只能出現唯一新增 run，而且 ID 必須等於此次 POST 的回傳值；沒有回傳、無法唯一辨識、指到舊 run 或其他 run，一律拒絕，沒有「取最新一筆」的降級路徑。
這個參數與回傳格式見 [GitHub workflow dispatch API](https://docs.github.com/en/rest/actions/workflows?apiVersion=2022-11-28#create-a-workflow-dispatch-event)。

每個完整量測都再驗 repository ID／name、原 workflow path／ID、branch、完整 head、run ID／attempt、所有必要 job 成功與原 artifact 的 API provenance。
下載 ZIP 後對照官方 artifact digest；不能只看 artifact 存在或 run 總結為綠。
native 每個 suite、canvas 每個 section 各用一個完整成功 run；mutation 使用完整七片經原 verify 產出的同 run/attempt 成果。
目前 mutation 與 architecture 都需要更新時，會分別觸發原 workflow；mutation 自己附帶的 architecture 仍照原流程執行，沒有拼接或偷換它們的原件。
總控輪詢截止是 7200 秒，dispatch job 預算 130 分鐘；這只限制協調等待，不改動任一原測試的時限。
每次新增 dispatch、等待完成與進入發布前都重核現行 PR head/base；漂移就拒絕採入。

總控資料只用本次 run/attempt 的 `l2-context-*`、`l2-plan-*`、`l2-runs-*`、`l2-candidate-*`、`l2-published-*`、`l2-ci-*` 與 `l2-report-*` artifact，保留 14 天。
它們記錄原件來源與中間結果，不是替代原 importer 收據的新證明。
publication artifact 精確名為 `l2-published-<run_id>-<run_attempt>`，唯一 ZIP member 為 published.json。
JSON schema 為 geometry-evidence-publication/1，欄位只有 schema、pr_number、source_head、adopted_head、branch、base_sha、run_id、run_attempt。
CI 不接受額外欄位、其他 member、錯 digest、錯 run/attempt 或未成功的 publisher job。

### 5.4 採入後真的重跑原 CI，以及 required checks 的限制

不能依賴 GITHUB_TOKEN 更新分支後就無人介入地重跑 PR CI。
截至 2026-12-01 查閱的 [GitHub 官方規則](https://docs.github.com/en/actions/concepts/security/github_token)，一般 push 不會因此啟動 workflow；opened／synchronize／reopened 的 PR 事件可能產生待人工核可的 runs。
workflow_dispatch 是可直接建立 run 的例外。因此本片在非空採入提交後，另外 dispatch main 上原 integration-tests.yml。

這個入口有 pr_number、expected_head、parent_run_id、parent_run_attempt。
擁有者可直接使用；github-actions[bot] 必須證明同 repo 的父總控 run 由擁有者開始及重跑，來源是 main 版 evidence-adopt.yml，指定 attempt 的 Publish adopted evidence job 已成功，publication artifact 的 API provenance、digest、精確內容都相符。
父總控可仍 in_progress，因為 dispatch-ci 本身就是它後面的 job；不能要求整個父 run 先 completed，造成互等。

integration context 用 API 重讀現行 PR，核 expected_head，取得 merge_commit_sha，再讀 commit 的完整 parents，要求精確順序為 `[當前 base SHA, 當前 PR head SHA]`。
八個原 checkout 都指向這個真實合流 commit；沒有 merge SHA、父節點不符、head 漂移就拒絕，不能回退到 main 或只測 PR head。
registry migration 另以可信 helper 重讀 API 並核實際工作樹 HEAD/parents，保留原事件名稱與 GITHUB_SHA，不偽裝成 pull_request。
隔離端由同一原驗證器讀唯讀 API 快照，未知請求與缺資料直接拒絕，沒有網路 fallback。
一般 workflow_dispatch 擷取恢復原本「沒有隱含信任錨」的語意；L2 請求少 helper、事件名稱不一致或實際 merge 不符仍拒絕，不能降級成一般手動模式。
原 pull_request／main push 路徑不改語意；dispatch 採完整 scope，原 native/browser 矩陣、coverage、monotonic、成本與時限不放寬。

**GitHub 的 workflow/check suite 仍屬於 dispatch 的 main SHA。** 本片改的是實際受驗 checkout，沒有把 main 的成功搬貼成 PR head 的 required check。
這是 main dispatch 事件 SHA 與 checkout 分離後的限制；事件 SHA 定義見 [官方 workflow_dispatch 文件](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch)。
本片沒有 checks:write、沒有合成 PR 綠勾、沒有更換 required checks 或分支保護。
所以可減少原件觸發／下載／採入與正式 jobs 排程的人工來回，**尚不能宣稱 PR required checks 也全程自動到位或可以無人工合併**。
新 main dispatch CI 與原 PR required gate 的實際 GitHub 執行狀態均需另驗；尚未實跑時寫「未驗」。

### 5.5 取消、發布不明與重跑

總控被取消，不會連帶取消已分別 dispatch 的 producer workflows；經核對的原版本只有唯讀權限並受原 job 時限限制，但 §5.3 所列 branch 競態下的替換執行權限未由本片完全封住。
經核對的原 producer 完成也不會自行更新 PR。mutation／architecture 原 workflow 自己既有的 concurrency 規則不變，其他觸發可能讓其 run 被取消；總控看到不成功就停止採入。
只要 publisher 尚未開始，取消或任一前置失敗都不能更新 PR 分支。
但在原子 ref 更新呼叫已送出、網路回應或 publication upload 尚未完成的窗內，取消不等於更新必然沒發生。

若 publisher success／failure／cancelled 卻沒有有效 publication，回報必須寫「發布結果未確認」，核對本次 publisher 原始輸出、候選提交與 PR 現行完整 head，再決定後續處理。
只有有效 publication 才可報已採入 SHA；CI 觸發失敗時仍報已採入、CI 未驗，不回退、不自動重送整個採入。
空變動不建立空提交，也不重複 dispatch CI。原始量測 artifact 和總控報告會列 run/attempt 連結，供核對。

report 為 always() 的獨立 main job；它的四次可選 artifact 下載允許 continue-on-error，目的是在前置失敗或上傳缺失時仍能誠實留言。
此例外不在量測、stage、publisher 或其裁判上，不會把失敗轉成可採入。
整個 run 強制取消、runner 故障或留言 API 失敗仍可能沒有留言，不能把未出現留言當作無寫入的證明。
重跑會有新的 attempt 與獨立 artifact 名；不得借前一 attempt 的資料冒充本次成功。

### 5.6 權限核可 A／B

這一項屬使用者拍板的安全授權（repo AGENTS.md 將 token／登入／權限列為安全授權；本工作包也要求合併前明列權限設計）。
2026-12-05 已核可：使用者對決策包回覆「都照你的建議，推」，5b 的建議是選 A 並套 8 項上限，紀錄在[決策佇列.md 2026-12-05 決策包第 5b 題](https://github.com/ZhiQiYang/geometry-axiom/blob/9c1c5643fe907e4a7c9e0ff8fe00d5443a43b744/%E6%B1%BA%E7%AD%96%E4%BD%87%E5%88%97.md?plain=1#L83-L85)。下表保留核可前的兩個選項，核可的是 A。
技術方案與可審閱補丁先備妥，這份文件不代替核可紀錄；核可紀錄在 [L2-PERMISSIONS.md](../.github/scripts/L2-PERMISSIONS.md)「核可紀錄」一節。

| 選項 | 核可範圍與代價 | 建議 |
|---|---|---|
| A：核可本片 owner-only 自動採入 | 核可上表各 job 的短效 GITHUB_TOKEN 權限：兩個可信 dispatch job 的 actions:write、唯一可信 publisher 的 contents:write、report 的 issues:write。只在 main、只對本 repo 非 fork 的 open PR、一個非 force evidence-only 子提交；不含 PAT、外部 API key、main 更新、merge 或 required-check 替代。沿用 5.3 與人工 dispatch 相同的 branch 執行範圍。單次派發上限 8 項：任務數超過 8 項 → `L2_PLAN_TASKS` 整批拒絕、零派發，改走人工；提高上限等同更改權限範圍（決策包 5b）。 | 若接受既有 owner 對 PR branch dispatch 的執行範圍，建議 A，以減少後續人工來回；須經獨立審查與真 runner 驗收，不能把權限核可誤寫成競態已消除或正式 CI 已驗。 |
| B：暫不核可自動發布權限 | 不啟用本片寫入 workflow，繼續使用原四種人工觸發／下載／採入程序；保留測試與本份設計供後續核可。這不是已實作另一套 artifact-only 自動模式。 | 若不接受 bot 更新 PR 分支或 5.3 的既有執行範圍，建議 B；明確保留人工等待，不宣稱 L2 自動採入已啟用。 |

## 6. 原拒絕規則對照

原工具的來源與拒絕語意已逐類列在第 2–4 節；下表對到本片實際呼叫、額外信任邊界與測試，不以設計文字代替實作。

### L2 實作拒絕對照

本次權限補強另加下列具名控制；原表各判定仍須保留：

| 缺口或負控制 | 修正位置 | 新測試入口／具名案例 |
|---|---|---|
| 子程式繼承憑證、只有局部命令隔離 | `evidence_adopt.command`、`l2_execution.run_action` | `Isolation.test_original_command_does_not_inherit_runner_credentials`、`test_plan_and_stage_use_whole_process_boundary` |
| main 整合執行 PR 程式、快取與字型 action | `l2_job_shell.Job`、兩份 workflow | `JobShellTests.test_every_candidate_step_uses_controller_and_main_bootstrap`；`Isolation.test_workflows_disable_cache_and_wrap_dispatch_programs` |
| 私有輸出被當宿主命令、符號或硬連結逸出 | `l2_execution.collect`、`l2_job_shell.Job.collect` | `test_collector_checks_parent_links_hardlinks_and_size_before_export`、`test_process_output_is_captured_without_workflow_command_forwarding` |
| YAML 不變但量測程式、轉遞依賴或 import 選擇被換掉 | `verify_producer_sources`；plan／dispatch／checked_original 三處接線 | `ProducerSourceHardening.test_each_measurement_controller_is_pinned_without_workflow_changes`、Python／JavaScript 轉遞、shadow、mode、symlink 與快照案例 |
| 一般手動 registry 被誤當 L2、L2 缺 helper 反而降級 | `registry_migrate.trusted_base` | `RegistryHardening.test_ordinary_actual_dispatch_keeps_no_trust_anchor`、`test_l2_workflow_without_helper_does_not_downgrade`、事件不一致與真 merge 案例 |


以下 `source path:line` 是本片交付檔案的實際行號，與第 2 節基底行號分開。
測試檔均位於 `.github/scripts/`；`檔案::類別.方法` 指可單獨執行的真測試方法，JS 則列 node:test 的原 test 名。
測試只證明所列案例；沒有將合成 API、原件或 gate 替身當作正式 Actions 驗收。各入口的實跑／未驗狀態見第 8–9 節。

| 拒絕情形 | 本片守門（source path:line） | 實際測試方法／具名斷言 |
|---|---|---|
| 非 owner、由其他人重跑、非 main／非可信 dispatch | `.github/scripts/evidence_adopt.py:86`、`.github/scripts/evidence_adopt.py:376` | `test_evidence_adopt.py::AdoptionTests.test_only_owner_can_trigger_or_rerun`／`P536L2_OWNER_AND_RERUN_OWNER`；`test_trigger_must_be_trusted_main_dispatch`／`P536L2_TRUSTED_MAIN_DISPATCH`。 |
| 下載的 context 自行更換 PR／head／base，脫離隔離 prepare job 的固定輸出 | `.github/scripts/evidence_adopt.py:638`、`.github/scripts/evidence_adopt.py:646`、`.github/workflows/evidence-adopt.yml:81` | `test_evidence_adopt.py::AdoptionTests.test_artifact_context_cannot_change_trusted_prepare_pr_head_or_base`／`P536L2_CONTEXT_BOUND_TO_PREPARE_OUTPUTS`；同案也核對六個後續 job 都有 `L2_PREPARED_PR`、`L2_PREPARED_HEAD`、`L2_PREPARED_BASE` 接線。 |
| fork、repo 身分不同、已關閉 PR 或 head 是 main | `.github/scripts/evidence_adopt.py:93` | `test_evidence_adopt.py::AdoptionTests.test_fork_and_foreign_repository_are_rejected`／`P536L2_NO_FORK`；`test_closed_pr_and_main_head_are_rejected`／`P536L2_OPEN_NON_MAIN_PR`。 |
| PR head 或 base 漂移 | `.github/scripts/evidence_adopt.py:104`、`.github/scripts/evidence_adopt_actions.py:18` | `test_evidence_adopt.py::AdoptionTests.test_head_and_base_drift_are_rejected`／`P536L2_PIN_HEAD_AND_BASE`；`test_evidence_adopt_actions.py::ActionTests.test_head_drift_stops_other_dispatches`／`P536L2_ACTIONS_HEAD_DRIFT_STOPS`。 |
| producer YAML／action bytes 不同，或 dispatch run 不是此次 API 回傳且唯一新增的 run | `.github/scripts/evidence_adopt_actions.py:33`、`.github/scripts/evidence_adopt_actions.py:51`、`.github/scripts/evidence_adopt_actions.py:61` | `test_evidence_adopt_actions.py::ActionTests.test_producer_workflow_drift_is_rejected_before_dispatch`／`P536L2_ACTIONS_TRUSTED_PRODUCER`；`test_dispatch_requires_direct_response_and_matching_run`／`P536L2_ACTIONS_DIRECT_DISPATCH_ID`；`test_ambiguous_new_runs_are_not_guessed`／`P536L2_ACTIONS_NO_LATEST_GUESS`。 |
| 任務數超過 8 項 → `L2_PLAN_TASKS` 整批拒絕，任何 dispatch 前生效（決策包 5b） | `.github/scripts/evidence_adopt.py:42`、`.github/scripts/evidence_adopt.py:386`、`.github/scripts/evidence_adopt_actions.py:346`、`.github/scripts/evidence_adopt_stage.py:162` | `test_evidence_adopt_actions.py::ActionTests.test_plan_over_task_cap_rejects_before_any_dispatch`／`P536L2_ACTIONS_TASK_CAP`、`P536L2_ACTIONS_TASK_CAP_NO_DISPATCH`；`test_plan_at_task_cap_dispatches_every_task`／`P536L2_ACTIONS_TASK_CAP_VALUE`、`P536L2_ACTIONS_TASK_CAP_POSITIVE`。 |
| run 失敗／未完成，或 run 綠但必要 job 失敗 | `.github/scripts/evidence_adopt.py:114`、`.github/scripts/evidence_adopt.py:125` | `test_evidence_adopt.py::AdoptionTests.test_failed_or_unfinished_run_is_not_receipt_success`／`P536L2_RUN_MUST_SUCCEED`；`test_failed_job_even_with_success_run_is_rejected`／`P536L2_JOB_MUST_SUCCEED`。 |
| job/run attempt 不符、artifact 過期／錯來源／缺失／digest 不符 | `.github/scripts/evidence_adopt.py:125`、`.github/scripts/evidence_adopt.py:134`、`.github/scripts/evidence_adopt_actions.py:124`、`.github/scripts/evidence_adopt_actions.py:140` | `test_evidence_adopt.py::AdoptionTests.test_run_head_and_job_attempt_must_match`／`P536L2_RUN_HEAD_ATTEMPT`；`test_expired_wrong_name_or_wrong_origin_artifact_is_rejected`／`P536L2_ARTIFACT_ORIGIN`；`test_evidence_adopt_actions.py::ActionTests.test_real_failed_run_attempt_change_missing_artifact_and_bad_digest_reject`／`P536L2_ACTIONS_BAD_DIGEST`。 |
| publication ZIP member 不精確，或 native archive bytes 不是官方下載 | `.github/scripts/l2_integration_context.py:108`、`.github/scripts/evidence_adopt_native_payload.py:61` | `test_l2_integration_context.py::IntegrationContextTests.test_receipt_artifact_provenance_digest_and_exact_members`／`P536L2_CI_ARTIFACT_MEMBERS`；`test_evidence_adopt_native_payload.py::NativePayloadTests.test_archive_must_be_the_official_download`／`P536L2_NATIVE_OFFICIAL_ARCHIVE_BYTES`。 |
| native 真失敗、錯執行 head／attempt、原始來源不穩定 | `.github/scripts/evidence_adopt.py:143` | `test_evidence_adopt.py::AdoptionTests.test_native_true_failure_cannot_be_imported`／`P536L2_NATIVE_TRUE_FAILURE`；`test_native_head_attempt_and_source_stability_are_bound`／`P536L2_NATIVE_EXECUTION_BINDING`。 |
| native receipt 與當前不可變 source bytes 或重新讀取的 API 身分不符 | `.github/scripts/evidence_adopt_native_payload.py:49`、`.github/scripts/evidence_adopt_native_payload.py:78` | `test_evidence_adopt_native_payload.py::NativePayloadTests.test_binding_uses_actual_head_source_bytes`／`P536L2_NATIVE_ACTUAL_SOURCE_BYTES`；`test_live_api_attempt_must_match_receipt`／`P536L2_NATIVE_LIVE_API_ATTEMPT`。 |
| pending count 不是原 report 的 count，或已存在的具名斷言被重寫 | `.github/scripts/evidence_adopt_native_payload.py:28`、`.github/scripts/evidence_adopt_native_payload.py:35` | `test_evidence_adopt_native_payload.py::NativePayloadTests.test_pending_count_must_equal_original_report`／`P536L2_NATIVE_CENSUS_DERIVED`；`test_existing_count_cannot_be_rewritten`／`P536L2_NATIVE_EXISTING_COUNT_IMMUTABLE`。 |
| native cost 非原量測公式、上界超限／截頂，或 historical 成本被重新標記 | `.github/scripts/evidence_adopt.py:157`、`.github/scripts/evidence_adopt_native_payload.py:83`、`.github/scripts/evidence_adopt_native_payload.py:86` | `test_evidence_adopt.py::AdoptionTests.test_cost_margin_comes_from_measurement_without_capping`／`P536L2_COST_DERIVED_NO_CAP`；`test_evidence_adopt_native_payload.py::NativePayloadTests.test_cost_must_equal_fixed_measured_formula`／`P536L2_NATIVE_EXACT_COST_FORMULA`；`test_historical_cost_cannot_be_relabelled`／`P536L2_NATIVE_HISTORICAL_COST_IMMUTABLE`。 |
| canvas 只有 pending／真正 stale source 可重新量測；壞 receipt、其他段及既有 pin 不能放行 | `geometry-web/canvas_registry.js:1035`、`geometry-web/canvas_registry.js:1045`、`geometry-web/canvas_registry.js:1049` | `test_l2_canvas_import.cjs` 的 `L2_CANVAS_PLAN_LISTS_ONLY_PENDING_AND_STALE_SOURCES`、`L2_CANVAS_MEASUREMENT_CANNOT_IGNORE_CORRUPT_RECEIPT`／`L2_CANVAS_CORRUPT_IS_NOT_STALE`、`L2_CANVAS_MEASUREMENT_CANNOT_IGNORE_ANOTHER_SECTION_OR_LEGACY_PIN`／`L2_CANVAS_MEASUREMENT_KEEP_LEGACY_PIN`。 |
| canvas source closure／raw measurement 不符，或 candidate 自選 count／cost／receipt bytes | `.github/scripts/evidence_adopt_canvas_payload.py:144`、`.github/scripts/evidence_adopt_canvas_payload.py:168`、`.github/scripts/evidence_adopt_canvas_payload.py:205` | `test_evidence_adopt_canvas_payload.py::CanvasWriterTests.test_source_dependency_must_match_immutable_head_bytes`／`P536L2_WRITER_SOURCE_HEAD_CLOSURE_REQUIRED`；`test_candidate_cannot_choose_a_cheaper_cost`／`P536L2_WRITER_COST_FROM_ORIGINAL_ONLY`；`test_candidate_cannot_choose_different_assertion_count`／`P536L2_WRITER_COUNT_FROM_ORIGINAL_ONLY`；`test_invalid_raw_measurement_is_rejected_by_the_original_verifier` 的 `R386_CANVAS_COST_RESULT_COUNT` 斷言。 |
| mutation 只允許 stale／unrun 規劃完整家族；survived／invalid／blocked 不可藉重跑洗掉 | `.github/scripts/evidence_adopt.py:164`、`.github/scripts/evidence_adopt_stage.py:137`、`.github/scripts/evidence_adopt_payload.py:158` | `test_evidence_adopt.py::AdoptionTests.test_only_stale_or_unrun_requests_complete_mutation_family`／`P536L2_MUTATION_WHOLE_FAMILY`；`test_survived_invalid_blocked_are_not_rerun_permission`／`P536L2_MUTATION_BAD_REJECTED`；`test_mutation_plan_cannot_hide_bad_record_or_wrong_head`／`P536L2_MUTATION_PLAN_BINDING`。 |
| mutation 必須完整七片、全表、同一 head/run/attempt；不得替換執行原件或拼部分來源 | `.github/scripts/evidence_adopt_payload.py:122`、`.github/scripts/evidence_adopt_payload.py:135`、`.github/scripts/evidence_adopt_payload.py:154` | `test_evidence_adopt_payload.py::PayloadTests.test_official_mutation_mapping_is_accepted`／`P536L2_PAYLOAD_OFFICIAL_MAPPING`；`test_official_original_parts_do_not_mix_attempts`／`P536L2_PAYLOAD_ORIGINAL_ATTEMPT_BOUNDARY`；`test_original_summary_must_match_real_head_and_one_attempt`／`P536L2_PAYLOAD_OFFICIAL_HEAD_ATTEMPT`；`test_evidence_adopt.py::AdoptionTests.test_origin_parts_keep_single_head_run_and_attempt`／`P536L2_SINGLE_ORIGIN`。 |
| 重封 mutation record／summary／ledger、少 dependency、夾帶額外 object 或改非 rerun ID | `.github/scripts/evidence_adopt_payload.py:208`、`.github/scripts/evidence_adopt_payload.py:270`、`.github/scripts/evidence_adopt_payload.py:277` | `test_evidence_adopt_payload.py::PayloadTests.test_resealed_object_cannot_replace_official_execution`／`P536L2_PAYLOAD_NO_RESEALED_RECORD`；`test_resealed_summary_and_recompressed_different_ledger_are_rejected`／`P536L2_PAYLOAD_RAW_ORIGIN_BYTES`；`test_partial_dependency_chain_is_rejected`／`P536L2_PAYLOAD_COMPLETE_CHAIN`；`test_ids_not_in_rerun_plan_cannot_be_adopted`／`P536L2_PAYLOAD_RETAIN_CURRENT_FRESH`。 |
| partial migration、只改 format、漏舊 ref、重排舊 ref bytes，或 candidate 自稱完整 ID 清單 | `.github/scripts/evidence_adopt.py:458`、`.github/scripts/evidence_adopt.py:542`、`.github/scripts/evidence_adopt_payload.py:186`、`.github/scripts/evidence_adopt_payload.py:255`、`.github/scripts/evidence_adopt_payload.py:277` | `test_evidence_adopt.py::AdoptionTests.test_migration_enumerates_complete_source_tree_instead_of_candidate_claims`／`P536L2_MIGRATION_IDS_FROM_IMMUTABLE_TREE`；`test_evidence_adopt_payload.py::PayloadTests.test_migration_cannot_publish_format_without_all_old_references`／`P536L2_PAYLOAD_COMPLETE_MIGRATION`；`test_migration_cannot_reformat_even_equivalent_reference`／`P536L2_PAYLOAD_NO_REF_REENCODING`。 |
| architecture 的非 STALE 拒絕不可被新綠覆蓋，migrate 必須先於採入且不得做 merge | `.github/scripts/evidence_adopt_stage.py:142`、`.github/scripts/evidence_adopt_stage.py:362` | `test_evidence_adopt_stage.py::StageTests.test_plan_classifies_only_architecture_stale_as_runnable` 的 `ARCHITECTURE_INVALID` 斷言；`test_migration_is_before_import_and_does_not_merge`／`P536L2_MIGRATE_BEFORE_ADOPTION`、`P536L2_NO_MERGE_IN_ADOPTION`。 |
| architecture 缺原 raw bundle、改 raw bytes、錯 input key／origin 或額外非官方 bundle | `.github/scripts/evidence_adopt_stage.py:264`、`.github/scripts/evidence_adopt_payload.py:301`、`.github/scripts/evidence_adopt_payload.py:313`、`.github/scripts/evidence_adopt_payload.py:321` | `test_evidence_adopt_payload.py::PayloadTests.test_architecture_raw_file_cannot_be_replaced`／`P536L2_PAYLOAD_NO_ARCHITECTURE_REWRITE`；`test_architecture_partial_bundle_is_rejected`／`P536L2_PAYLOAD_ARCHITECTURE_COMPLETE`；`test_architecture_unofficial_extra_bundle_is_rejected`／`P536L2_PAYLOAD_NO_EXTRA_ARCHITECTURE`。 |
| stage 最後一個原 gate 失敗，必須零 candidate／零遠端更新並回復整批 | `.github/scripts/evidence_adopt_stage.py:378`、`.github/scripts/evidence_adopt.py:323` | `test_evidence_adopt_stage.py::StageTests.test_final_check_failure_leaves_no_candidate_and_clean_stage`／`P536L2_FAILURE_ZERO_CANDIDATE`、`P536L2_FAILURE_ROLLBACK`；`test_evidence_adopt_pipeline.py::PipelineTests.test_final_original_gate_failure_rolls_back_and_never_reaches_publisher`／`P536L2_PIPELINE_FAILURE_ZERO_REMOTE_UPDATE`、`P536L2_PIPELINE_FAILURE_NO_COMMIT`。 |
| 受保護路徑、非計畫輸出、symlink／gitlink／非 100644 mode | `.github/scripts/evidence_adopt.py:184`、`.github/scripts/evidence_adopt.py:276`、`.github/scripts/evidence_adopt.py:306`、`geometry-web/canvas_registry.js:1263` | `test_evidence_adopt.py::AdoptionTests.test_output_path_allowlist_and_protected_paths`／`P536L2_PROTECTED_PATHS`；`test_publish_rejects_protected_symlink_and_gitlink_entries`／`P536L2_NO_LINKED_OR_PROTECTED_PUBLISH`；`test_transaction_gitlink_is_rejected_without_changing_head`／`P536L2_TRANSACTION_NO_GITLINK`；`test_l2_canvas_import.cjs` 的 `L2_CANVAS_NEW_IMPORT_DESTINATION_REJECTS_SYMLINKS`／`L2_CANVAS_WRITE_CANNOT_FOLLOW_SYMLINK`。 |
| server CAS 內 head 競態、非直接子提交、force／空提交 | `.github/scripts/evidence_adopt.py:282`、`.github/scripts/evidence_adopt.py:292`、`.github/scripts/evidence_adopt.py:297` | `test_evidence_adopt.py::AdoptionTests.test_race_inside_server_compare_and_swap_cannot_overwrite_remote`／`P536L2_SERVER_COMPARE_AND_SWAP`；`test_publish_creates_one_direct_child_and_atomic_nonforce_update`／`P536L2_ONE_COMMIT_ATOMIC_UPDATE`；`test_publish_noop_does_not_create_empty_commit`／`P536L2_NO_EMPTY_COMMIT`；`test_evidence_adopt_pipeline.py::PipelineTests.test_race_inside_ref_update_preserves_real_concurrent_head`／`P536L2_PIPELINE_CONCURRENT_HEAD_PRESERVED`。 |
| CI 以 main／舊 head／錯序或不完整 parents 冒充 PR 真合流樹 | `.github/scripts/l2_integration_context.py:162`、`.github/scripts/l2_integration_context.py:166`、`.github/scripts/l2_integration_context.py:173` | `test_l2_integration_context.py::IntegrationContextTests.test_merge_parents_cannot_be_wrong_reordered_or_incomplete`／`P536L2_CI_REAL_MERGE_PARENTS`；`test_registry_dispatch_rechecks_actual_checkout_and_parents`／`P536L2_CI_REGISTRY_ACTUAL_MERGE`；`test_no_checkout_fallback_when_merge_is_missing`／`P536L2_CI_MERGE_SHA`。 |
| bot 的父 run／attempt／publisher 不可信，publication 原件錯來源，或 registry helper bytes 被替換 | `.github/scripts/l2_integration_context.py:74`、`.github/scripts/l2_integration_context.py:91`、`.github/scripts/l2_integration_context.py:99`、`tests/registry_migrate.py:132` | `test_l2_integration_context.py::IntegrationContextTests.test_parent_attempt_workflow_and_job_are_verified`／`P536L2_CI_PARENT_ATTEMPT`、`P536L2_CI_PUBLISH_JOB_SUCCEEDED`；`test_receipt_artifact_provenance_digest_and_exact_members`／`P536L2_CI_ARTIFACT_PROVENANCE`；`test_registry_entry_on_real_synthetic_git_merge`／`P536L2_CI_REGISTRY_TRUSTED_HELPER`。 |
| 已發布後 CI 失敗，不得回退；publication 缺失不能誤報零發布 | `.github/scripts/evidence_adopt_actions.py:160`、`.github/scripts/evidence_adopt_actions.py:197` | `test_evidence_adopt_actions.py::ActionTests.test_uncertain_publish_is_not_reported_as_zero_write`／`P536L2_ACTIONS_UNKNOWN_PUBLICATION`；`test_evidence_adopt_pipeline.py::PipelineTests.test_ci_failure_keeps_published_child_and_reports_unverified`／`P536L2_PIPELINE_PUBLISHED_NOT_ROLLED_BACK`、`P536L2_PIPELINE_CI_UNCONFIRMED`。 |

## 7. 來源、必修與關閉對照

### 來源對照

| 來源 | 本包使用方式 | 被取代的內容 |
|---|---|---|
| main 43d7e01f98515d894cbd3a539391efcb0cc51e7c 的四種正式 workflow／工具 | 原命令、原 receipts、原驗收語意與固定守門 | 只取代人工逐張觸發／下載／採入的協調步驟。 |
| PR #504 的既有採入案例 b707c1e2 | 任務列出的既有採入背景，非本包要重採的原件 | 無；不重封該次歷史證據。 |
| PR #505 與 EVIDENCE-CANDIDATES.md | 已在基底的 immutable candidates、migrate 順序與原工具 | 無；不重造 store 或縮小 freshness 閉包。 |
| 工作包 L1 | 交付索引格式若已定案則附之 | L2 不自行冒稱 L1 格式已採納。 |

### 必修對照

| 任務要求／盤點所得缺口 | 本包須解決位置 | 驗證要求 |
|---|---|---|
| 四種人工來回 | 協調 workflow 與固定參數的腳本 | 一次開始、只做需要種類、全部成功後一筆採入。 |
| 多個 canvas pending 無法逐筆完整採入 | 原 canvas importer 的原子批次入口 | 多段全綠可採；任一真失敗／錯原件時不留下部分採入。 |
| GITHUB_TOKEN 推送後正式 CI 不會自然啟動 | 受控原 integration dispatch 接線 | 精確新 head／合流樹，原 scope／coverage 不變。 |
| 原 adapter 會 import PR 程式碼 | 無寫憑證執行／可信 writer 分工 | writer 不執行 PR 程式碼、artifact 或 hooks。 |
| head 漂移、半套原件、不同 run 拼接 | API 身分與原工具驗收、原子發布 | 合成資料逐情形拒絕，遠端零變更。 |

### 關閉清單

| 項目 | 本系列落地後處理 |
|---|---|
| 既有 PR #504、#505 | 已作為 main 依賴，不因本包重開或要求關閉。 |
| 其他在途產品 PR | 本包不整合其產品差異，不提供關閉授權。 |
| issue #536 | L2 只是六包之一；本包落地不代表整張 issue 可關閉。 |

## 8. 驗證層級與未驗

此文件是來源盤點與設計。實際 T-only 紅、T+P 綠、具名撤回 0/1/0、原始 stdout/stderr 與結束碼由交付索引分開列明。
合成 repo 測試只證明協調器與拒絕邊界，不能冒稱已跑真 GitHub workflow、正式測量、真 Chromium 或產品 L4。
`test_evidence_adopt_pipeline.py` 串接實際 prepare、plan、dispatch、stage、validate_candidate、publish、dispatch-ci、report，使用真正的合成 Git objects／commit／expected-old ref 更新。
其中 API、producer 與原完整 registry／mutation／architecture gates 都明確為測試替身；native importer 真跑既有 import_ci_cost，只有 registry 枚舉與遠端傳輸以合成資料代入。
這四案分別驗成功只多一個直接子提交、末端 gate 失敗零發布及 staging 清理、原子更新內的競態保留並行 head、發布後 CI 失敗不回退。
合成通過只能關閉接線與失敗路徑的程式層疑問，不能把替身輸出當成本次正式量測證據。
未執行的正式 workflow／真實發布與 CI 重跑均標「未驗」；權限設計已於 2026-12-05 取得使用者核可（見 5.6）。
不修改需求帳的產品完成層級；workflow 在經核可合併、真實操作驗收前，不宣稱已解決所有 PR 的落地等待。

## 9. 可重跑命令與驗證狀態

以下從 repo 根目錄執行，使用 Python 3、Node 24 與 Git。命令是本地程式驗證入口，沒有觸發遠端量測或發布。
測試與撤回的 stdout、stderr、exit code、受驗檔 SHA-256 由交付索引保存；改過檔案後，先前的綠燈不會自動變成新版本已驗。

### 9.1 九個新增測試入口

~~~sh
python3 -B .github/scripts/test_evidence_adopt.py
python3 -B .github/scripts/test_evidence_adopt_actions.py
python3 -B .github/scripts/test_evidence_adopt_payload.py
python3 -B .github/scripts/test_evidence_adopt_stage.py
python3 -B .github/scripts/test_evidence_adopt_native_payload.py
python3 -B .github/scripts/test_evidence_adopt_canvas_payload.py
python3 -B .github/scripts/test_evidence_adopt_pipeline.py
node .github/scripts/test_l2_canvas_import.cjs
python3 -B .github/scripts/test_l2_integration_context.py
~~~

現檔的案數依上述順序為 32、16、19、10、9、11、4、11、14，共 126 案；actions 含 8 項上限的兩案（`test_plan_over_task_cap_rejects_before_any_dispatch`、`test_plan_at_task_cap_dispatches_every_task`，決策包 5b）。
core 新增的兩案明確驗可信 Git tree 枚舉 migration IDs，以及 context 必須綁定 prepare job 的 PR／head／base；payload 的第 19 案驗「只發布 format 卻未保存全部舊 refs」必須拒絕。
案數是測試清單，不是正式量測 count，也不是分片成本；每個入口是否通過仍看該次結束碼與原始輸出。

### 9.2 六個具名撤回入口

先建立 repo 外的新輸出目錄，再依序執行。actions／CI 的撤回會暫時修改其受驗實檔並在 finally 還原；因此不要與其他編輯或測試並行。

~~~sh
L2_RECHECK="$(mktemp -d "${TMPDIR:-/tmp}/geometry-l2-recheck.XXXXXX")"
python3 -B .github/scripts/evidence_adopt_core_withdrawals.py --out "$L2_RECHECK/core"
python3 -B .github/scripts/evidence_adopt_native_payload_withdrawals.py --out "$L2_RECHECK/native"
python3 -B .github/scripts/evidence_adopt_payload_withdrawals.py --out "$L2_RECHECK/payload"
python3 -B .github/scripts/evidence_adopt_registry_withdrawals.py --out "$L2_RECHECK/registry"
python3 -B .github/scripts/test_evidence_adopt_actions.py --withdrawals "$L2_RECHECK/actions"
python3 -B .github/scripts/test_l2_integration_context.py --withdrawals "$L2_RECHECK/ci"
~~~

每一組都必須是原實作 exit 0、撤回 exit 1、還原 exit 0，而且中間紅在指定斷言；import/setup ERROR、錯誤訊息巧合或尚未執行，都不算通過。
六個入口目前分別列 8、7、7、8、8、6 組，共 44 組，已有各組的本地 `0／1／0` 原始紀錄。
重跑結果在各目錄的 results.json 或 summary.json；涉及新來源版本時，須以該版重新執行的記錄判定，不沿用舊 source hash 的撤回紀錄。

### 9.3 原 scanner 與三個既有回歸入口

~~~sh
python3 -B tests/architecture_contract.py --root . --manifest geometry-core/domain-decoupling/product-architecture.json
python3 -B tests/test_architecture_contract.py
python3 -B tests/test_product_architecture.py
python3 -B .github/scripts/test_evidence_workflow.py
~~~

本地實跑紀錄分別是 scanner 的 diagnostics 空陣列、205 個 architecture unit tests、18 個 product architecture tests、5 個既有 evidence workflow tests 通過。
這些原入口的成功可核對程式結構、完整閉包及原 CI 接線；正式 architecture 原件仍由原 workflow 產生，不能由這份本地回歸記錄手寫收據。

### 9.4 實跑與未驗分開

**已有本地實跑：** 新測試的 T-only 具名紅、T+P 綠、六種撤回入口的原始輸出、真合成 Git pipeline，以及上述 scanner／205／18／5 回歸。
受驗版本、個別入口 exit code 與實際 bytes/hash 以交付索引為準；本文件不把先前實跑擴張成後續版本的驗證。

**未驗：** GitHub 真 runner 對產品 PR 的原 native／canvas／mutation／architecture 量測、真 artifact 傳輸與伺服器端發布、發布後正式 CI run 的結果、PR required checks 是否已就緒。
本權限設計的使用者核可已於 2026-12-05 取得（見 5.6），不屬未驗。
合成 pipeline 的 API、producer 與完整原 gate 替身不列入這些正式結果；主張減少人工步驟也不等於已達成產品 L4 或可以合併。

### 9.5 2026-12-02 權限補強的重播入口

~~~sh
python3 -B .github/scripts/test_l2_execution_isolation.py
python3 -B .github/scripts/test_l2_job_shell.py
python3 -B .github/scripts/test_evidence_adopt_sources_hardening.py
python3 -B .github/scripts/test_evidence_adopt_registry_hardening.py
python3 -B .github/scripts/l2_execution_withdrawal.py --out /tmp/l2-execution-withdrawals
python3 -B .github/scripts/l2_job_shell_withdrawal.py --output /tmp/l2-job-withdrawals
python3 -B .github/scripts/evidence_adopt_sources_withdrawals.py > /tmp/l2-source-withdrawals.json
python3 -B .github/scripts/test_evidence_adopt_registry_hardening.py --withdrawals /tmp/l2-registry-withdrawals
~~~

撤回請在拋棄式工作副本循序執行，輸出使用新的 repo 外目錄；部分 driver 會暫改受驗檔再還原，不能與編輯或其他測試並行。
registry 相容回歸另附合成 Git 與具名撤回原件。
本機沒有 Docker；命令參數、憑證清單、原驗證器快照、真合成 Git、假 Docker 的停止後收集及來源負控制已測，
不能說成真容器核心隔離已驗。正式 pull／run、sudo 準備與清理、原產品量測、完整 Geometry integration、
mutation／architecture freshness 以及 GitHub cache／發布／required checks 行為仍須正式環境驗收。
既有證據若因控制檔變更而 stale，應真跑原流程取得新原件，不改 hash 續綠。
