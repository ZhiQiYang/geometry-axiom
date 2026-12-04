# 第 4 線 #562 固定隔離樹的正式量測對帳

核對對象為 #560 的 2642119c、H4 最終 2bc6102e、#562 整合父樹 43ef9d1d、修後 0a01fc5f 及只採兩份 native 成本的 a45857bf。每個完整 SHA 見 [來源索引](sources.json)。五階段 T／P 與原驗收歸屬見 [#128 正式索引](https://github.com/ZhiQiYang/geometry-axiom/issues/128#issuecomment-7334036198)。

## Native 的 35 項

逐一讀取 409 項原宣告，將 43ef9d1d 至 0a01fc5f 的四個變更路徑與每個 files 相交。只命中下表兩個 node 套件。將 H4 35 項逐項交給原 tests/native_registry.py 的 measurement_binding，再比 H4 最終、整合父及修後三樹。35 項的 H4 與整合父輸入相同，修後只有這兩項改變。其餘 407 項的原宣告與其登錄的成本來源檔均未受這四檔變更影響。兩個產品 JS 沒有出現在全體 409 項的成本 files。詳見 [逐項完整指紋](native.json) 與 [全庫交集](native.json)。

|H4 階段|正式套件|來源與可採狀態|
|---|---|---|
|01|`node:h4_preview_preflight`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`node:h4_r03_preflight`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`node:h4_timber_preflight`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`node:y3-pending-message`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`node:z3_frontend_lifecycle`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`node:z3_native_session`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_transaction_properties`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_y3_candidate_arbitration`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_y3_shared_slot_model`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_y7_leases`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_y7_runner_contracts`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_y7_transaction_contracts`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|01|`py:test_z3_transaction_model`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`node:h4_pf6_handoff`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`node:h4_pf6_native`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`node:panel_fill_builder_host`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`node:panel_fill_builder_session`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`node:panel_fill_builder_ui`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`py:test_panel_fill_builder_app_view`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|02|`py:test_panel_fill_builder_transport`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|03|`py:test_panel_fill_snapshot`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|03|`py:test_panel_fill_snapshot_intake`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`node:h4_pf4b_bridge`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`node:panel_fill_snapshot_host`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`node:panel_fill_snapshot_session`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`node:panel_fill_snapshot_workspace`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`py:test_panel_fill_snapshot_owner`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|04|`py:test_panel_fill_snapshot_transport`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|05|`node:panel_fill_spatial_ui`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|05|`node:pf5_space_face`|第 4 線接縫改測具，a45857bf 已採。[原件 18/18](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47086411411/artifacts/15710325387)|
|05|`node:pf5_space_face_intake`|第 4 線接縫改測具，a45857bf 已採。[原件 1/1](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47086411589/artifacts/15709287930)|
|05|`py:test_pf5_geometry_oracle`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|05|`py:test_pf5_mutation_evidence`|H4 與 #562 的完整 suite_binding 相同，原 importer 已產出[三檔獨立提交](https://github.com/ZhiQiYang/geometry-axiom/commit/dd37eb762353bf2fbc7e9bd770094b8d344d7341)。[原件 4/4](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46098152415/artifacts/15243883632)|
|05|`py:test_pf5_space_face_native`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|
|05|`py:test_pf5_spatial_native`|H4 登錄時待量，已查來源沒有對應正式原件。需取得符合目前輸入的正式量測。|

32 項待補的查核範圍涵蓋六個來源 PR 的原 head、H4 十個 T／P 階段與原 #560 的固定 head，以及這六個來源 PR 分支上成功的 native-suite-measure.yml。其他分支可能另有原件。已比對 [固定 head 索引](sources.json) 與 [來源分支索引](sources.json)。#486 量測的[原件識別及目前 suite_binding](native.json)均已保存。

a45857bf 只新增／更新正式 importer 所產六個檔案。兩份原報告的 suite_binding、通過數與 0a01fc5f 相符。pf5_space_face 原件雜湊以 393e22ad 開頭，pf5_space_face_intake 以 36b68122 開頭。[六檔採入包](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47090224517/artifacts/15709539757)

## Canvas 的 6 個上游候選

原 #560 缺這六段。H4 最終、43ef9d1d 和 0a01fc5f 均為 candidate、assertions 0、cost null。依官方 strict sourceClosure 重算，三樹六段的模組與遞迴依賴指紋逐段相同。六個正式產物名稱各查一次均為零。已查 [GitHub 回傳](sources.json) 與 [完整路徑及指紋](canvas.json)。

|H4 首見階段|段|#562 目前 strict 指紋（前 16 碼）|處置|
|---|---|---|---|
|01|P4923|`b93d29f827e1ec31`|H4 首次正式量測|
|01|P4953|`5ff6559a1681bd00`|H4 首次正式量測|
|01|P5354|`293d89fec8bc77a3`|H4 首次正式量測|
|02|P1286|`199222ab9a9e430a`|H4 首次正式量測|
|04|P5073|`283d3b1e9ca1209c`|H4 首次正式量測|
|05|P1285|`8eb89504adc150a9`|H4 首次正式量測|

## 原 #560 可沿用的八段與三個過期 driver

八個既有模組均取原 Actions ZIP，核 ZIP 雜湊與已提交收據一致，再把原 manifest、stdout、stderr 與 0a01fc5f 的模組指紋送原 canvas_registry.verifyMeasurement。八項回傳與原收據 measured 完全相同。此判定只適用這兩個固定版本。

|正式段|原成本斷言數|原 ZIP|
|---|---:|---|
|P1162|504|[產物 14986010926](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/45533080138/artifacts/14986010926)|
|P1231|754|[產物 14979994206](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/45521801073/artifacts/14979994206)|
|P2057|137|[產物 15293439247](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46221488773/artifacts/15293439247)|
|P4921|40|[產物 15286564180](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46204609912/artifacts/15286564180)|
|P5121|23|[產物 15625036040](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46915155558/artifacts/15625036040)|
|P5191|37|[產物 15446138127](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46560278648/artifacts/15446138127)|
|P5341|33|[產物 15630085647](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46922376677/artifacts/15630085647)|
|P5344|23|[產物 15630869064](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46922392298/artifacts/15630869064)|

三個受審 driver 的 scripts 均綁 geometry-web/serve.py。該檔在原 #560 的 Git blob 為 8d5d6c4552aa546529d0dbadee92f3e76ddb462c，在 H4、43ef9d1d 及 0a01fc5f 為 268626c795d710f4e0a9a789a6e4f5e7b576be94。H4 的 builder/snapshot 路由變更已使三個 driverIdentity 指紋改變。三者在第 4 線接縫前後的指紋不變。將現存十個同名官方 ZIP 各依 GitHub digest 核原件後，逐份直接比對 manifest.driver_sha256，沒有一份吻合 H4／#562 的新指紋。應由引入該 serve.py 的整合來源取得相符正式量測。

|正式 driver|#562 目標指紋|已排除原 ZIP|
|---|---|---|
|P2052|`2c6d1931b067f5a2ded4f6d16e01cc3bf0ee4fe5624fe1b0812e23c971d8477e`|[14737557625](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44981096790/artifacts/14737557625)、[14732356182](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44967289686/artifacts/14732356182)、[14731957591](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44967159122/artifacts/14731957591)|
|P2055|`6a1fe991aab1537e675aecc0175948844f64248075898b5c3b734e3a01378f9b`|[15318390986](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46280828834/artifacts/15318390986)、[15317179549](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46279645811/artifacts/15317179549)、[15302759351](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46244350440/artifacts/15302759351)、[15286184436](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46204533452/artifacts/15286184436)|
|P20551|`26384e97b2b9a625077b87ec2e0d129a5637cac4822a5b615a201ffdb3f86c4b`|[15318356938](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46280832933/artifacts/15318356938)、[15318125175](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46279645123/artifacts/15318125175)、[15303732814](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46244350492/artifacts/15303732814)|

### 成本邊界與正式驗收

117 個 canvas 片段由 100 個 legacy、14 個獨立模組和 3 個受審 driver 構成。100 個 legacy 原片段的 Git blob 與 #560 相同，三份 baseline archive 的 blob 在四樹一致。這批 legacy 片段依原規格保留 cost null。固定樹沒有 units／slots 收據目錄。逐段成本判準是 strict sourceClosure 或 driverIdentity，後者計入 scripts、dispatch、受審定義及所有 files。逐一比對 14＋3 套正式指紋，43ef9d1d 與 0a01fc5f 全部吻合。四檔在這 17 個檔案閉包內的交集為零。

另核 tests/helpers/canvas_shards.js::loadPlan 所用的完整 JS 掃描。以本版原 AST 對 cdp_test.js 和分片 helper 算得 88 檔，再對五個入口的 literal require 遞迴核 90 檔，兩個交集均為零。正式量測仍由目前 runtime 執行整段；受測產品會在瀏覽器中載入兩個產品 JS。逐段成本的原程式以 sourceClosure、sourceFiles、driverIdentity 取證，沒有將任意畫面上的應用程式 JS 列為該段成本的隱含輸入。此對帳只判斷可重用的正式成本，未執行本次樹的 full browser、native、突變或架構驗收。

可重算資料列在 [八份模組原裁判輸出](canvas.json)、[十份 driver manifest 的指紋與原件識別](canvas.json)、[分片來源閉包](sources.json) 以及 [legacy 輸入](sources.json)。

## #486 的獨立採入

固定基底為 a45857bf。唯讀 GitHub Actions 使用該樹的原 CLI，從原 run 46098152415、job 140834232724、artifact 15243883632 讀取 report.json。量測 0.5951123237609863 秒，成本規劃上限定為 2000 毫秒，沿用先前 ceil(秒數 × 1.5 + 1) × 1000 的算法。工作流程及固定工具 blob 見 [import.yml](.github/workflows/import.yml)。

官方採入工作已通過。採入提交以 a45857bf 為唯一父提交，僅含一份 4 項計數宣告、一份成本與一份保留原 GitHub 識別及 ZIP 的內容雜湊收據。第 6 線可將三檔提交接到適用樹，再對落地後的實際輸入跑原守門。[採入提交](https://github.com/ZhiQiYang/geometry-axiom/commit/dd37eb762353bf2fbc7e9bd770094b8d344d7341)、[唯讀工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290797186)、[輸出原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290797186/artifacts/15818494248)。
