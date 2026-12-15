# CI 與合流（現行做法索引）

> 2026-12-04 自 `AGENTS.md` 原文搬出（按需閱讀）。本檔只整理流程與文件位置，細節以所連文件為準。

## CI 與合流（現行做法索引，2026-11-14 整理）

本節只整理目前實際在用的流程與文件位置，不新增規則；細節以所連文件為準。

- **CI 組成**：`Geometry integration`（`.github/workflows/integration-tests.yml`）＝path scope、native 12 片（片數單一來源 `tests/native_shards.py` 的 `CI_SHARD_COUNT`）加
  `native complete coverage`、browser 矩陣（canvas 3 片：兩個 legacy 區塊＋獨立模組片，見 `tests/CANVAS-EVIDENCE.md`；assembly、documents、grid、space、timber），以及
  `browser (canvas) complete coverage`。只有 PR 的全部變更都被 `.github/scripts/ci_path_scope.py` 判為
  native-only 的文件或測試時，才略過 browser 矩陣；公理層、實際供瀏覽器使用的文件、瀏覽器測試相依檔仍全跑，
  push 事件或路徑不明也全跑。canvas complete coverage 仍會重算 scope 並驗證守門。
  路徑原則見 `決策佇列.md` 2026-10-13 🔒；分片規劃見 `tests/NATIVE-SHARDING.md`。
  R06、R11 另有依路徑觸發的瀏覽器突變 workflow。
- **突變證據過期**：由原 `python tests/mutate.py --check` 判定；除了來源與 include 閉包，還核對突變定義、
  裁判與夾具（bridge 含 `tests/*.py`、`tests/*.c`、`tests/fixtures/**/*.scene`、根目錄 `*.scene`）、
  工具與執行收據；同平台另核對編譯命令／指紋，快取執行檔存在時也核對其指紋與 bytes。完整條件見 `tests/MUTATION-EVIDENCE.md`。
  merge commit 的 SHA 改變本身不使證據過期，但不能只憑「合入 main」或部分檔案未變就保證新鮮，仍以原 `--check` 為準。
  原始帳本在 Git 保留為固定歷史 seed；新證據採入 `.github/evidence/mutations/` 的逐筆引用與內容雜湊檔。
  先執行 `python -B .github/scripts/evidence_records.py materialize --root .`，才以原 `--check` 檢查當前視圖；
  Geometry native 亦先物化，再由原 120 秒 mutation-check 檢查固定路徑，不接受環境變數改指別份帳本。
  需要真重跑時仍在 PR 分支觸發 `Mutation evidence`；完整原件通過原 supervisor 的 binary／raw／全表檢查後，
  用 `evidence_records.py adopt` 採入 `mutation-complete-evidence`，不得直接提交物化後的舊帳本路徑。
  採入先驗完整新帳本；仍 fresh 的舊記錄保留原引用，stale／unrun 才採新原件。不能改 execution.head 或改雜湊續綠。
  收據與目前輸入相符，不等於此次又核驗了執行檔 bytes；原執行與本次 freshness 分開記錄。細節見 `tests/MUTATION-EVIDENCE.md`。
- **架構證據與衍生檔衝突**：`tests/mutants_results.json` 及 `geometry-core/domain-decoupling/` 下的
  `product-architecture-scan.json`、`product-architecture-receipt.json`、`PRODUCT-ARCHITECTURE.md` 保留固定歷史 bytes，
  不再在 PR 內覆寫。架構的新收據、報告、scan 與六份原始輸出原樣採入 `.github/evidence/architecture/`；
  完整輸入鍵不同就必須真跑原三命令，不能挑另一份綠燈。`Geometry integration` 的 `repo evidence freshness`
  對實際 checkout（PR 為合併結果）核完整來源、inventory、原件雜湊與突變全表；沒有吻合證據就失敗。
  只有架構輸入改變時，觸發獨立 `Architecture evidence`（`.github/workflows/architecture-evidence.yml`），
  採入 `architecture-repo-evidence` 後再驗證；這個成功不代表重新跑過突變，也不解除原 native／browser／終審守門。
  不同突變的引用各自合併；同筆引用衝突不可用 ours／theirs 掩蓋，先在合併結果以原守門核對，必要時真重跑。
  同目錄的 `product-architecture.json` 仍是來源 manifest；它的衝突或來源 pin 不符須先審查、修正來源，
  再跑原 scanner 與架構驗證，產生器不會修復來源 manifest。正典閱讀器 HTML 衝突仍走下方「正典重建與驗證」。
- **合併**：由本機 Claude 合併（使用者 2026-10-14 授權），或由雲端 Claude 合併（使用者 2026-12-09 授權 🔒，見 `決策佇列.md`）。
  合併前要同時滿足下列條件。其中三項是使用者 2026-12-09 同意的原條件：checks 全綠、獨立審查者沒有阻擋、
  PR 不含任何等使用者決定的題目；「用 merge commit」與「合併後回報使用者」寫在同一則提問裡，使用者一併答了「我同意」；
  「審查者不是該 PR 的實作者」與「末行 A–F」出自 2026-12-05 第 3 題 🔒；其餘是 Claude 自訂的守門，不是使用者原話。
  條件：有一則針對當下 head × 當下 main 的獨立終審，正文寫著兩者完整 SHA，結論沒有阻擋，
  依 `.github/prompts/adversarial-review.md` 的 A–F 六項逐項判定且末行寫「A–F 全部不成立：是」，審查者不是該 PR 的實作者
  （ChatGPT 已停用，終審由雲端 Claude 的獨立審查者做）；checks 全部通過，或只有 browser 依上面的路徑規則略過；
  該審查之後沒有新的阻擋留言；沒有 CHANGES_REQUESTED；PR 不含任何等使用者決定的題目。
  合併用 merge commit，一律比對 head（`--match-head-commit <head>` 或 REST 的 `sha`），合併後在 PR 留合併紀錄並回報使用者。
  main 每前進一次，其餘 PR 都要對新 main 重新終審。
- **重活的現行分工（協調者摘要，非使用者原話）**：測試、閱讀器重建與工作樹等耗資源工作交雲端執行。
  環境原則見 `決策佇列.md`「2026-10-30 測試移出本機」；雲端分工與技術問題處理見該檔兩則 2026-11-02 決定。
  本機實機驗收與緊急備援沿用 2026-10-30 決定；需要使用者電腦上的檔案或狀態，照上面「不問使用者技術問題」第 2 點處理。
