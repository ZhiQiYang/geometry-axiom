# R15 S2：原生第二模板的局部驗證原件

這份目錄保存本片執行時產生的命令、結果、標準輸出／錯誤、來源雜湊及獨立審計。原始檔案從 `/tmp/r15-research` 逐 bytes 複製，沒有把舊 head、路徑、結束碼或 `acceptance` 改成較新的狀態。**這是局部開發驗證，不是正式 CI acceptance、完整 native／browser 驗收或整體 R15 完成證據。**

固定整合基準為 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。不同原件記錄自己的執行 head 與 source hash；工作樹測試不能只靠 commit SHA 推定來源相同。來源是否相同以該原件的 bytes／雜湊判定，不把將來提交的 SHA 回填到舊收據。

## 本機與遠端 T／P 對應

發布時一般 `git push` 因認證不可用 exit 128，改由 GitHub Git-data connector 在指定分支 `codex/r15-second-template-s2-20261209` 建立相同 tree。以下是發布方提供、且本機 tree 已核對的映射；遠端 commit SHA 因提交 metadata 不同而改變，原執行收據保留當時本機 SHA，不回填成遠端 SHA。

| 階段 | 原執行的本機 commit | 發布到指定分支的遠端 commit | 相同 tree |
|---|---|---|---|
| T | `7de48218d0fa98d49f7f4d4ab7663dde09d9f8f5` | `d48dd69a3eb64718bc31792c02c2db1eb8120bc6` | `7c72886d0556c457f9b2c5e5799a4e32619e5a44` |
| P | `5abd3c61e2b945a1f662531c56968809c41255a9` | `fbaf5bb56d054dee0dccaa7dae9aba9d878b430c` | `a033f275dd27ff45bb89848911d1ae66edc22781` |

tree 對應只證明被發布的版本化檔案相同，不表示遠端已另跑過測試，也不會自動使任何 formal evidence 變成 fresh。原件中的時間、工作樹 source hash 與 acceptance 狀態仍各自有效。結構資料另見 [publication-map.json](publication-map.json)。

## 原件索引

| 範圍 | 入口 | 原始結果與證明範圍 |
|---|---|---|
| 原生 T | [native/T.command.json](native/T.command.json)、[T.result.json](native/T.result.json)、[T.stderr.log](native/T.stderr.log)、[T-source-sha256.json](native/T-source-sha256.json) | exit 1；18 個測試方法，共 43 筆 failure 記錄（含 subtest），具名 `R15_NATIVE_TEMPLATE_MISSING`。沒有把 import／setup error 當成所需的紅燈。 |
| 原生 P | [native/P.command.json](native/P.command.json)、[P.result.json](native/P.result.json)、[P.stderr.log](native/P.stderr.log)、[P-native-commands.json](native/P-native-commands.json) | 18／18，exit 0；逐步編譯、連結與 client 的 argv、stdout、stderr、來源 SHA 保留在 P-native-commands。它包括實體隔離的 K＋第二模板路徑。 |
| 任一模板依賴守門 T／P | [guard/T-direction-result.json](guard/T-direction-result.json)、[P-direction-result.json](guard/P-direction-result.json)，同目錄 raw／unittest logs | T 為 8 項中 5 通過、3 個具名註冊缺失 failure；P 為 8／8。K→W 違規包含 C 直接與傳遞 include、Python、JavaScript，不能只攔 woodworking 字串。 |
| 守門負控制 | [guard/probe-any-template.log](guard/probe-any-template.log)、[probe_any_template.py](guard/probe_any_template.py)、[P-direction-raw.log](guard/P-direction-raw.log) | 含 woodworking、明架及未來未知模板；0→1→0 方向反例、未登錄來源拒絕、撤回守門的正常斷言紅燈。 |
| 原架構掃描器既有測試 | [guard-existing-scanner.log](guard-existing-scanner.log) | 205／205，原始 unittest log。沒有改原 scanner 的接受方向表。 |
| 語意突變 | [mutations/summary.json](mutations/summary.json)、[source-manifest.json](mutations/source-manifest.json)、[raw.log](mutations/raw.log) | `main-every-fixed-two`、`world-x-plus-one`、`bom-total-plus-one` 各為 0→1→0。每組保留 mutation.diff、baseline／mutant／restored 的 source 文字、命令、結果與輸出；編譯／連結成功後由正常 oracle 斷言捕獲。 |
| 來源保全 | [source-preservation.json](source-preservation.json) | 70 個登錄 K 來源相對固定 main 相同；原件記錄既有產品與既有測試改動數皆 0，以及公理 LF 雜湊。新增 W 登錄不是修改 K 算法。 |
| P 架構掃描 | [P-architecture-scan.stdout](P-architecture-scan.stdout)、[P-architecture-scan.stderr](P-architecture-scan.stderr) | 原始 JSON：`ok=true`，376 sources、866 edges、0 diagnostics；另有 6 個 trusted sources 不解析。這次掃描不替代正式 architecture evidence／repo freshness。 |
| 基準回歸 | [regression/selection.json](regression/selection.json)、[run.command.json](regression/run.command.json)、[run.result.json](regression/run.result.json)、[run.report.json](regression/run.report.json)、[children/](regression/children/) | 固定 main 上選定 30 suites、344 tests，0 fail／skip，exit 0。選取條件與全部 child 原件保留；這不是全部 native suite。 |
| 最終 P 的選定回歸 | [regression-final/README.md](regression-final/README.md)、[final-summary.json](regression-final/final-summary.json)、[final-progress.json](regression-final/final-progress.json)、[verification.json](regression-final/verification.json) | 相同 30 suites、344／344，0 fail／skip／環境錯誤／crash。原 runner 的 30 份採用報告皆 `acceptance=false`，來源穩定、既有 suite entry files 與基準 byte 相同。首輪鎖阻擋及補跑原件完整保留，採用檔由 selected_reports 明列。 |
| #502 精確原件回歸 | [regression/z6-exact-main-k.command.json](regression/z6-exact-main-k.command.json)、[result.json](regression/z6-exact-main-k.result.json)、[stdout.log](regression/z6-exact-main-k.stdout.log)、[stderr.log](regression/z6-exact-main-k.stderr.log)、[z6-source/verified-upstream.json](z6-source/verified-upstream.json) | #502 head `89c8d07b973ef11c5c8a25841d78d072bba24095` 的精確原件接固定 main K，14／14，exit 0。verified-upstream 保留 blob SHA／SHA-256；沒有將未合併的 #502 產品複製進本片實作。 |
| P 草稿獨立審計 | [audit/README.md](audit/README.md)、[axiom-audit.md](audit/axiom-audit.md)、[result.json](audit/result.json)、[harness.c](audit/harness.c) | 960 組配方：288 成功、672 明確拒絕；另 2 個界限案例。檢查關聯端點、世界座標、BOM 與失敗 out 保全。ASan／UBSan 開啟；LeakSanitizer 未驗。草稿 header 與交付 header 的差異另見下節。 |

上述各命令對應的 stdout／stderr 都原樣保留，包括空檔。未保存編譯執行檔、object、`__pycache__`、語法檢查副本與 audit 工作樹重複檔；mutation 的各階段來源文字是負控重現的原件，予以保留。

## 最終來源的選定回歸

完整凍結原件已原樣納入 [regression-final/](regression-final/)。最終結論讀 [final-summary.json](regression-final/final-summary.json)，其中 `selected_reports` 指向 30 份採用報告：木工具名 20 suites／240 tests、既有 rectangular 3／24、相關來源／產品／相容 7／80，合計 30／344，全部通過。

首輪完成 24 套／290 項，其餘 6 套在測試啟動前受共用 `build.lock` 阻擋；第二輪 [retry/](regression-final/retry/) 補成 3 套／30 項，剩餘 rectangular 三套再次受鎖阻擋；第三輪 [retry-rectangular/](regression-final/retry-rectangular/) 按它們既有 `needs=[]` 宣告省去不需要的共用 `--build`，仍由原測試編譯真隔離 K／recipe，24 項全過。首輪 `summary.json` 刻意保留為未完成摘要，沒有改成最終結果；每輪命令、失敗／未跑與補跑的 stdout／stderr／result 原樣保存。

30 份原 runner 報告維持 `acceptance=false`。新增 suites 尚未有正式 CI census，原 aggregate 的 `R386_NATIVE_EXACT_EXPECTED` registry 阻擋原件也保留；沒有關閉守門、手填 expected count／成本或把本地 `--measure-suite` 包裝成正式 acceptance。

第一套原始 stdout 記錄 bridge／model-base 由舊指紋實際重建為本片來源，並由原 runner 驗來源與 binary SHA。其後其他建置曾占用共用鎖、使 sidecar 暫時消失，最後共享 bridge 又觀察到基準指紋。因此**不能宣稱整理時共享 binary cache 仍為本片 fresh**；實際測試時的 fresh 檢查、各輪 source-before/source-after 與來源穩定證據都在原件。這些限制不以改原收據或刪除共用鎖處理。

## 獨立審計的版本與環境界線

`audit/` 的 `native.h` 是當時審查副本，SHA-256 為 `ee20b253e554413a196d48bd7631212180474ad526af08c7d8122e44d8043883`。交付 header 加入兩行 perimeter 說明，SHA-256 為 `9a9c5be380fb936729d22dd5d7ea2b2838f8e5bef4c22ecedee84fafbf50e0cb`；差異只在註解。`native.c` 相同，SHA-256 為 `043cdcf6da04b555337dab56fa0a39fc284ef6c9cc317bea2566943a8e00ac3e`。詳見 [audit/draft-header-to-product.diff](audit/draft-header-to-product.diff) 與 [audit/delivery-source-comparison.json](audit/delivery-source-comparison.json)。不把草稿審查紀錄改標成對不同 bytes 的執行。

最終捕獲的 ASan／UBSan 執行 exit 0，compile／run stderr 為空；因 ptrace 環境不支援 LeakSanitizer，使用 `ASAN_OPTIONS=detect_leaks=0`，不能宣稱 leak 探測通過。初次全 warning 升 error 遇到既有 K `grid.c:44` 的 indentation 警告，沒有修改 K；實際成功命令與限制保留於 audit 原件。

審計的 9 項木工假設是**已隔離在 W/H 的接點**，不是 9 個新 bug。本片所用 pure K 路徑未找到木工政策殘留，亦不因此宣稱所有 R15 解耦或完整候選交易都已驗畢。

## 雜湊與重現

`manifest.json` 列本目錄每個證據檔的相對路徑、bytes、SHA-256 與複製來源；本 README 與整理時產生的差異／索引標記為整理資料，不偽裝成原始執行輸出。`SHA256SUMS` 包含所有交付文字檔與 manifest 自身的雜湊（排除 SHA256SUMS 自身）。可在本目錄執行：

```sh
sha256sum -c SHA256SUMS
```

原始 command 仍指向當時的 `/tmp` checkout／isolated installation。要重現須準備該固定來源與工具，依原始命令重新執行；不能只改 JSON 路徑或 head 就宣稱已重跑。這份 manifest 只保證整理後 bytes 可核對，不替代 formal CI census、成本、mutations freshness、architecture freshness 或合流驗收。
