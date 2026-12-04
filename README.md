# #563 H3 與第 4 線的正式成本核對

雙成本候選 `dc859aebb37914008fc56bf595d5b186cf9473a3` 的唯一父是 B188_D04 產品候選 `2fe7029b8039ce827c6397cf4731d67690e0b7f6`。四個變更檔由原 `tests/native_registry.py::import_ci_cost` 產生，包含兩個成本指標與兩個封存官方原件的內容定址 JSON。原本的規劃上限保留，舊收據仍在 Git。第 4 線的兩項已達 L2。[候選差異](https://github.com/ZhiQiYang/geometry-axiom/compare/2fe7029b8039ce827c6397cf4731d67690e0b7f6...dc859aebb37914008fc56bf595d5b186cf9473a3) · [採入與原裁判的四相重驗](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291410935/job/144900457974)

| 原套件 | 實測提交 | 正式原件 | 結果 | 原規劃上限 |
|---|---|---|---|---|
| `node:source_schedule_app` | `70ca10ee401c708577ee6a22968033d343ae3494` | [run 47290459178，artifact 15818434569](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290459178/artifacts/15818434569) | 16/16，略過 0，0.172092 秒 | 10000 ms |
| `node:b188_face_delete_key` | `2fe7029b8039ce827c6397cf4731d67690e0b7f6` | [run 47290827238，artifact 15819893040](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290827238/artifacts/15819893040) | 12/12，略過 0，0.124336 秒 | 2000 ms |

同一個原裁判在相同採入樹上逐件核得舊件紅、新件綠、撤掉新件紅、還原綠。舊件原文分別是 `R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: node:source_schedule_app` 與 `R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: node:b188_face_delete_key`。[完整輸入鍵、輸出檔 SHA 和原判結果](data/adopted.json)

## 變更歸屬

固定比對的五個版本為原 H3、原 #560 見證、隔離合成父、#563 產品 P，以及僅增 contextvars 宣告的 70ca10ee。隔離父至 P 的兩檔是 geometry-web/app.js 及 tests/test_source_schedule_app.js，P 到 70ca10ee 的一檔是架構 manifest。對照 387 份正式套件宣告的 files，這三檔只命中 node:source_schedule_app。13 個需量測的 canvas module／driver 在父、P、manifest 的來源身分也逐項相等。B188_D04 是之後獨立提交的第二項，未計入這三檔。[五個固定 SHA](data/refs.json) · [原裁判和全宣告交集](data/native.json) · [canvas 每檔輸入](data/canvas.json)

node:source_schedule_app 的來源在 #560 的 2642119c 是 20,035 bytes，SHA-256 開頭 424ffcfb。H3 與隔離父改為 20,078 bytes，開頭 2ce263be，已使舊收據過期。第 4 線再加 H3/G2 測試後為 20,892 bytes，開頭 1db05e92。現採入原件綁的是後者。B188_D04 的收據則綁定修後的 9,604 bytes，開頭 97105a9f。[逐代原鍵](data/native.json) · [兩個新收據](data/adopted.json)

## 原 H3 的 native 成本

由原 H3 在固定 main 增加的 15 份宣告中，2 份在與第 4 線合流時已有相符的 G2 原件，本次用目前原生登錄裁判對兩份已採收據逐一驗過。其餘 13 份仍為 pending-ci-census 且 cost 不存在。已讀回 GitHub 當時列出的 144 個 native-suite-measurement ZIP、逐份檢查 GitHub 摘要並解析 report.json。這 13 項均未找到同名 ZIP；原 #527 的成本目錄也沒有這批套件的已採原件。[H3 有效索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7333584388) · [量測目錄](data/native-artifact-catalog.json) · [逐件比對](data/native-official-matches.json)

| 原 H3 套件 | 目前可用的正式原件 |
|---|---|
| `node:g2_w1_followup` | 7 項，[46915131641 / 15622908874](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46915131641/artifacts/15622908874) |
| `node:h3_skeleton_ui` | 原 H3 待取得 census 與成本 |
| `node:h3_skeleton_viewer` | 原 H3 待取得 census 與成本 |
| `node:h3_space_lifecycle` | 原 H3 待取得 census 與成本 |
| `node:h3_space_snapshot` | 原 H3 待取得 census 與成本 |
| `node:h3_space_sources` | 原 H3 待取得 census 與成本 |
| `node:h3_walk_flow` | 原 H3 待取得 census 與成本 |
| `node:u3_face_lifecycle` | 原 H3 待取得 census 與成本 |
| `node:u3_face_skeleton` | 原 H3 待取得 census 與成本 |
| `node:u3_readonly_guards` | 原 H3 待取得 census 與成本 |
| `node:u3_reference_navigation` | 原 H3 待取得 census 與成本 |
| `py:test_g2_existing_host_timber` | 1 項，[46915145763 / 15625060919](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46915145763/artifacts/15625060919) |
| `py:test_h3_reflection` | 原 H3 待取得 census 與成本 |
| `py:test_h3_space_skeleton` | 原 H3 待取得 census 與成本 |
| `py:test_u3_face_projection` | 原 H3 待取得 census 與成本 |

兩份較早的 G2 ZIP 也有相同輸入身分，但當次 report.exit_code=1，不能採用；表中兩個已採用原件均通過。15 項以外，H3 同時修改了四個既有套件的來源。node:derived_host_presentation 的舊 ci-report 早在 H3 與隔離父就失效，原 #563 的 T/P 與 manifest 均未變動它；逐份讀取 13 個同名歷史正式 ZIP，沒有一份套件輸入鍵吻合該樹。node:source_schedule_app 的後續修正已在雙成本候選。node:hover_pick_scheduler 和 node:tests-js 沿用原 historical-timings，原格式不逐檔綁定新的 suite 原件。[四套原宣告、五代輸入與原判](data/inherited.json) · [13 個歷史 ZIP 的逐檔比較](data/inherited-candidates.json)

## Canvas 正式量測

固定隔離樹有 100 個沿用的 legacy 段、10 個獨立 module、3 個受審 driver。檢查逐段使用原 sourceClosure 或 driverIdentity，module 以原 verifyMeasurement、driver 以原 verifyDriverMeasurement 重驗已採 ZIP 內的原始輸出。下表列目前隔離樹對應的正式原件。P5193 與 P5353 同名官方原件數都是零，須由 H3 原線續處理。[各片原件與原裁判](data/canvas-official-matches.json)

| 片段 | 正式收據 | 已量斷言 |
|---|---|---|
| P1162 | [45533080138 / 14986010926](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/45533080138/artifacts/14986010926) | 504 |
| P1231 | [45521801073 / 14979994206](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/45521801073/artifacts/14979994206) | 754 |
| P2052 | [44981096790 / 14737557625](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44981096790/artifacts/14737557625) | 28 |
| P2055 | [46280828834 / 15318390986](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46280828834/artifacts/15318390986) | 53 |
| P20551 | [46280832933 / 15318356938](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46280832933/artifacts/15318356938) | 53 |
| P2057 | [46221488773 / 15293439247](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46221488773/artifacts/15293439247) | 137 |
| P4921 | [46204609912 / 15286564180](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46204609912/artifacts/15286564180) | 40 |
| P5121 | [46915155558 / 15625036040](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46915155558/artifacts/15625036040) | 23 |
| P5191 | [46560278648 / 15446138127](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46560278648/artifacts/15446138127) | 37 |
| P5193 | 原 H3 待正式量測 | — |
| P5341 | [46922376677 / 15630085647](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46922376677/artifacts/15630085647) | 33 |
| P5344 | [46922392298 / 15630869064](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46922392298/artifacts/15630869064) | 23 |
| P5353 | 原 H3 待正式量測 | — |

P5121、P5344 均已有 23 項的正式原件。H3 的 P5353 走查另在來源面設定入口報 9 綠、3 紅，隔離樹與原 H3 原文相同。這 3 紅還需 H3 修實際路徑後以同一裁判驗證。兩寬 #12 走查等實跑與此表的成本工作各有原件路徑。[P5353 及兩寬共同比對](https://github.com/ZhiQiYang/geometry-axiom/blob/d6695e78ff5ad950a8b89f50f5d64aeff13ecff6/README.md)

本次逐項成本只供這些固定來源使用。取用最新 #560 或其他來源、改動 suite 或 module 時，要以新樹執行原裁判。AE、ME、完整 native 與瀏覽器覆蓋另由實際整合結果驗收。[正式庫存核對](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291610922/job/144901110939) · [可重算腳本](proof/inventory.py)

第一次唯讀庫存的稀疏簽出少帶 geometry-core 的真 oracle 檔，原 driverClosure 當場拒絕，未產生完整比對。補齊相同 Git 來源再執行原裁判，正式庫存 job 成功。此差異未動產品或裁判。[首次庫存原錯](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291384456/job/144900367908)

## 重算方式

在可讀取 repository 與 Actions 原件的 Linux 環境，用 Git 簽出 70ca10ee，保留最少六層歷史。在該工作目錄執行下列指令。PROOF 指向此證據樹的 proof 目錄。團隊執行時的精確 supervisor 與環境保留在上列正式庫存 job。GitHub 的短期原件可能日後到期；本索引保留計算時的逐件結果及兩組本線官方 ZIP。

```sh
export RUNNER_TEMP="$(mktemp -d)"
python3 -Bu "$PROOF/inventory.py"
export H3_COST_OUTPUT="$RUNNER_TEMP/inventory"
export H3_NATIVE_TESTS="$PWD/tests"
python3 -Bu "$PROOF/inherited.py"
python3 -Bu "$PROOF/donors.py"
```

重算此次兩套採入時，簽出 B188_D04 修後 2fe7029b，令 RUNNER_TEMP 指向新的空目錄，再執行以下兩條原件採入驗證。

```sh
python3 -Bu "$PROOF/import.py" node:source_schedule_app
python3 -Bu "$PROOF/import.py" node:b188_face_delete_key
```
