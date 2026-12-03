# #560 完整產品在兩種已登記收據歷史下的原裁判結果

本表供 #548 獨立技術裁判核對。固定 main 為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，公開 #560 為 `0e7ec367fcf4aa12183646bc3770261f10ca81d5`。兩份受測樹的全部 44,491 個非突變檔案均有相同的相對路徑、Git mode 與 Git blob。所有 34,043 個公開樹相異 blob 均另讀原始 bytes，覆核 Git 物件 ID 與 SHA-256。[逐項結果與來源](comparison.json) · [正式產品提交](https://github.com/ZhiQiYang/geometry-axiom/commit/0e7ec367fcf4aa12183646bc3770261f10ca81d5)

| 原守門 | 五個成員的完整聯集，含正式產品修正 | 公開 #560，含 258a 階段收據 |
|---|---|---|
| evidence_records.py plan | exit 0、strict_exit 1、78 項須真重跑、0 項 blocking；M01 為 killed，原選擇為 `36205ae1b3b2bcc9c40028294ecd6ca6d3df7fe2e4f84459a64253748b609fd4`、run 46934480808 | exit 1，`EVIDENCE_RECORDS_REFUSED: ambiguous distinct fresh candidates: M01` |
| evidence_records.py check | exit 1，`EVIDENCE_RECORDS_REFUSED: original strict mutation check failed: {'killed': 66, 'crashed': 1, 'survived': 0, 'equivalent': 4, 'invalid': 0, 'stale': 78, 'blocked': 0, 'retired': 3, 'unrun': 0}; M61: geometry-core/parameters.inc 已變(紀錄 e4a734bcf0 / 現行 25fb76c795);#include 閉包內有檔案已變;裁判已變(run_tests.py 或被 TESTS 引用的夾具內容不同);bridge restoration pro` | exit 1，`EVIDENCE_RECORDS_REFUSED: ambiguous distinct fresh candidates: M01` |
| evidence_architecture.py check | exit 0，inputKey `d07af5c7704d05c1f0f7825d450032c95b617790688d9e173bb02c4575dacd90`，374 owned、314 exclusions、1 份原件 | exit 0，inputKey `d07af5c7704d05c1f0f7825d450032c95b617790688d9e173bb02c4575dacd90`，374 owned、314 exclusions、1 份原件 |
| evidence_candidate_monotonic.py | 六次原檢查皆 exit 0；候選 1724 份 | 六次原檢查皆 exit 0；候選 1873 份 |

原計畫、嚴格檢查與架構檢查都使用固定 main 的原檔，另外逐一確認其 Git blob 在公開產品相同。原 monotonic 分別以 main、#555、#545、#556、#552、#559 當 base，對兩個受測提交各跑六次。每次守門前後核對 checkout 的 HEAD、追蹤檔及未忽略的新檔。突變二進位的歷史執行、架構的新量測、完整整合 CI 與合併終審均另有各自的驗收。[兩份原計畫、原錯誤與完整逐項紀錄（GitHub 原 ZIP）](original-job.zip)

## 固定輸入與原件歸屬

1. GitHub-hosted runner 從固定 main 依先前 47083329925 的唯一組車順序，讀取完整歷史與五個真 head。原 `evidence_train.py --output` 只輸出至 runner 的暫存目錄；所產生的五個前綴 tree 與上次 `--dry-run` 逐一相同。第五站為 `e26f608b328a30149c026f6dcbe85a40fb651aa2`。五個完整成員及 SHA 見 comparison.json。[原五站的先前獨立實測](../five-members/README.md)
2. 從原五成員第五站加上公開版的 65 個非突變差異，在同一個暫存 repo 建立 detached 測試提交 `6b6852ef95d90172c7757e5422686b5d2c13bbd9`，tree `08ead3352eec5f09855508322ebe515058d5db9e`。其中包括各次正式成本、架構原件、測具、產品與需求帳。逐檔保存前後 mode/blob、SHA-256 及曾觸及該路徑的非合併提交；其中 65 檔又以 GitHub 的該提交檔案表核實了與公開版本完全相同的路徑及 blob。其餘所有非突變檔亦逐檔核對。[變更與來源提交](product-changes.json)
3. 暫存測試提交完整保留固定 main 與五個真成員的突變儲存集合。逐路徑核到 candidates 1724、ledgers 46、objects 4748、origins 46、refs 150、seed.json 1。公開版完整保有上述集合，另外有 candidates 149、ledgers 1、objects 149、origins 1，每一條路徑的 mode 與 blob 都與 `258a35d2367ae48dd3b465160346996671e76545` 的第一父差異吻合。該次 Git diff 在突變儲存區為 300 個新增、零改寫、零刪除。[兩份 M01 執行原件及實際首錯](../README.md) · [前一版來源與收據完整對帳](../reconciliation-264211/index.md)
4. 原 ZIP 內的 `nonmutation-equality.jsonl.gz` 含全部非突變路徑、mode、blob、長度、SHA-256；`member-union.jsonl.gz` 加列每一份原件原屬哪些成員；`public-additions.jsonl.gz` 保存全部階段新增路徑。公開 #560 的結果仍由該版本實際原守門決定。獨立審查方對正式合流處置的裁定尚待提出。[逐檔清單與各檔雜湊](artifact-files.json)

## 重算

固定版 runner 及每個原指令的逐字引數都在 ZIP 中。可在全新 Ubuntu 暫存環境，以 `RUNNER_TEMP` 指向全新空目錄執行 `python3 -B runner.py`，重新從公開 Git objects 核對兩個受測樹。腳本無產品 remote 寫入設定，所需網路僅公開 Git 讀取。原件共 6,413,901 bytes，下載 ZIP 的 SHA-256 與 GitHub artifact digest 同為 `942e80bb24a80a48cf243bb5d12d2ba6e0007a0492b373a672ce3fa39c2e173f`。[唯讀載具](https://github.com/ZhiQiYang/geometry-axiom/commit/7f5febe986df498f9784e81eecb1e95f69e5ded4) · [GitHub 工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47097680280/job/144222882141) · [GitHub artifact](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47097680280/artifacts/15715552054)
