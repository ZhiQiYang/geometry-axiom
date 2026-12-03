# 第 4 線純五成員末站與公開 #560 的唯讀對帳

固定 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，依序加入 #555、#545、#556、#552、#559。重算五站 Git tree 時，只讓 Git 在隔離暫存物件目錄產生計算中需要的樹。五個 tree 僅在逐一吻合原工具 ZIP 後才拿來比對。原末站為 `e26f608b328a30149c026f6dcbe85a40fb651aa2`，公開 #560 是 `2642119cae13c3ee5d7cbb33cac9d5b9054c41f9`。兩樹共 344 個路徑不同，44 個在突變儲存區以外，另外 300 個全部為新增。[原 dry-run、完整 SHA 與原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/blob/ab30fcdbf6795965c84a84d0507886f5b30bee92/five-members/README.md)

## 不可變突變候選

| 固定成員 | 分支全部候選 | 比 main 新增 | 公開 #560 中相同路徑、模式與 Git blob |
|---|---:|---:|---:|
| #555 | 1497 | 0 | 1497 |
| #545 | 1575 | 78 | 1575 |
| #556 | 1497 | 0 | 1497 |
| #552 | 1646 | 149 | 1646 |
| #559 | 1497 | 0 | 1497 |

main 有 1,497 份候選。成員聯集去重後 1,724 份；公開 #560 內有 1,873 份，每項成員來源歸屬也與原工具末站的逐檔 owner 清單吻合。公開版多出 149 個候選，路徑、模式與 blob 的完整集合等於 `258a35d2367ae48dd3b465160346996671e76545` 相對第一父 `313755fb5c323638ab7fa1993e1494860412d4ab` 的 149 個新增候選。連同 149 份 CAS object、1 份 origin 及 1 份 ledger，整個 300 路徑差集逐一等於該提交的突變差異。每一個 ID、input key、候選 SHA-256 與 Git blob 見 JSON 的 `public_extras`。[1,724 筆聯集與 149 筆差集](candidate-preservation.json) · [全部 300 份物件](mutation-paths.json) · [三份原始採入的交叉核對](https://github.com/ZhiQiYang/geometry-axiom/blob/75da863924c926c4a8b2710bfe8321f8cd8b339b/README.md)

## 44 個非突變變更

以下列出每一條路徑與產生公開版最後位元組的整合線提交。兩個 SHA 表示該檔先後由兩次整合線提交變更，完整 SHA、前後 mode 與 Git blob 都在逐路徑資料裡。[完整對帳 JSON](reconciliation.json)

| 路徑 | 檔案狀態 | 提交 |
|---|---|---|
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/PRODUCT-ARCHITECTURE.md` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-cli.stderr` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-cli.stdout` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-product.stderr` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-product.stdout` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-unit.stderr` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/architecture-unit.stdout` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/bundle.json` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/product-architecture-receipt.json` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/19e75590f354e49d6c77320deb8f6ce958823c4686928b595d9f9c0a0ff2027e/product-architecture-scan.json` | A | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/PRODUCT-ARCHITECTURE.md` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-cli.stderr` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-cli.stdout` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-product.stderr` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-product.stdout` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-unit.stderr` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/architecture-unit.stdout` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/bundle.json` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/product-architecture-receipt.json` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/03abde09b93dbeaff68cd726e5d0c81857f60c0df51919a84c93e50f752603dc/fc2869d285734ddf535514ea3fd3e90db97fb3ae8efcd2a391ff4ba27aceda7a/product-architecture-scan.json` | A | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/PRODUCT-ARCHITECTURE.md` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-cli.stderr` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-cli.stdout` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-product.stderr` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-product.stdout` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-unit.stderr` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/architecture-unit.stdout` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/bundle.json` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/product-architecture-receipt.json` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `.github/evidence/architecture/19f1d91d735edcf0a4ce10d098f91206d54b1cf051194aaaf33974e069b6c170/696d58d00b4bc5720cd4fff628e248dbfb5209056fbe2fe245703e5f042c28e5/product-architecture-scan.json` | A | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |
| `geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-web/uiux_review_test.js.json` | M | [420250c9](https://github.com/ZhiQiYang/geometry-axiom/commit/420250c9a3d924f2b3c787942b1b28ea97f4568a) |
| `geometry-web/grid-system-workspace.js` | M | [1c4eb218](https://github.com/ZhiQiYang/geometry-axiom/commit/1c4eb2182f1cdb45c4858b01da3ea202507a8d53) |
| `geometry-web/parameters.js` | M | [65352e2c](https://github.com/ZhiQiYang/geometry-axiom/commit/65352e2c0c30510be764b3adc32aa4af24db772c) |
| `geometry-web/uiux_review_test.js` | M | [f59979fc](https://github.com/ZhiQiYang/geometry-axiom/commit/f59979fcd847f0950a83b7a837f5222d4235f5f1) → [fb5002d7](https://github.com/ZhiQiYang/geometry-axiom/commit/fb5002d7b3e98895d2ca84b8601addb0d77d662a) |
| `tests/diagnostics/derived_host_registry_adversary.py` | M | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/fixtures/l4_native_history.json` | A | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/fixtures/l4_native_main_16f64b65_overlay.json` | A | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/historical_native_registry.py` | A | [194fd522](https://github.com/ZhiQiYang/geometry-axiom/commit/194fd522504af370867c18ae58c94bae7f1857a8) |
| `tests/l4_main_fixture_overlay.py` | A | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/native-costs.d/node__derived_host_presentation.json` | M | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/registry-evidence/native/8ae05d9e9ba524552b0ddb6cd28f36a4c081d94c39f496288c2ce2f8632f6fff.json` | A | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/test_derived_host_presentation.js` | M | [97c332c2](https://github.com/ZhiQiYang/geometry-axiom/commit/97c332c25a516ebd176728bfc4916b76984001a1) |
| `tests/test_unittest_runner.py` | M | [194fd522](https://github.com/ZhiQiYang/geometry-axiom/commit/194fd522504af370867c18ae58c94bae7f1857a8) |
| `需求帳.md` | M | [660d788d](https://github.com/ZhiQiYang/geometry-axiom/commit/660d788d62a994882feb0a4d3f99f8ac76cb3d9c) → [911d162f](https://github.com/ZhiQiYang/geometry-axiom/commit/911d162fc554b8a28adf8900da76f92ac5ce235a) |

## 成本及架構原件

三份架構 ZIP 均從正式工作的 artifact digest 重算，並把每份九個輸出和 bundle.json 逐一核對到公開版 Git blob。

| ZIP 內 input key／receipt | 受測提交 | 正式工作 | 採入提交 |
|---|---|---|---|
| `03abde09b9/fc2869d285` | `a93211f009c182f2a30c67317f6bd1b1b2829977` | [46923775175](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46923775175/artifacts/15632255185) | [3007ab54](https://github.com/ZhiQiYang/geometry-axiom/commit/3007ab5415d3940aafafbda4e99a29a735b1ab83) |
| `03abde09b9/19e75590f3` | `313755fb5c323638ab7fa1993e1494860412d4ab` | [47061670857](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47061670857/artifacts/15697955227) | [258a35d2](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) |
| `19f1d91d73/696d58d00b` | `420250c9a3d924f2b3c787942b1b28ea97f4568a` | [47077694830](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47077694830/artifacts/15706025362) | [2642119c](https://github.com/ZhiQiYang/geometry-axiom/commit/2642119cae13c3ee5d7cbb33cac9d5b9054c41f9) |

正式 `node:derived_host_presentation` 成本取自 `b01d39a8d0820ee1df08462754a979106bc7a32a`，原測量 31/31，3.992 秒，規劃上界 30,000 ms。確認收據內嵌原 ZIP 與 GitHub artifact 的雜湊相等，解出的 report.json 與收據內的報告一致。它由 `97c332c25a516ebd176728bfc4916b76984001a1` 隨 R205D 及原測具一起接入。[正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46917694277/artifacts/15626512233) · [兩份來源的固定比對](https://github.com/ZhiQiYang/geometry-axiom/blob/952f2f0d8993ba5cd73255218a4845e4bd47b74a/index.json)

此對帳只涵蓋兩樹內容、候選保留與原件來源。舊候選是否對新的產品輸入 fresh、架構是否對新的完整輸入吻合，仍由原守門判定。本次沒有執行採入、挑選紀錄、變更 refs 或發布任何分支。
