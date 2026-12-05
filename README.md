# #546 合流後的 H7 真瀏覽器走查與十八項撤回

受測提交為 `8f835697d022be5296ac8c84a477dee3e0ab6e46`；產品指紋為 `8cba4770e03fb2fceec40680fbccf612136a1aef082e290bc4ad70cf79b4343b`。這次 Actions 整體結論是 failure。五個走查工作各自保留原始 exit 1，撤回工作成功。每寬各用獨立服務和瀏覽器。報告均為 `acceptance: false`。[Actions 工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268) · [唯讀載具](https://github.com/ZhiQiYang/geometry-axiom/blob/9d30cdf512b14193d8b06343b6749f65f0417912/.github/workflows/h7-reconnect-probe.yml)

普通走查八次各通過 20／41 步。五個房間均已建正式輪廓與放置，同案孔柱樑、五個完成面、鋪排、宿主與來源主格已走到。首個實際缺口是 `H7_BATCH_UI`，其後 20 步為 not-run。4001 mm 校準負控兩次皆在第三步 `H7_CALIBRATION_20MM_PER_UNIT` 被拒，後續 38 步未執行。十次的基礎設施錯誤都是零。整屋骨架、採購、保存及冷開仍未驗。

已核 GitHub 六份 ZIP 的雜湊、每寬的 checkout SHA、產品指紋、退出碼、步驟及 312 個 manifest 檔案內容（八個一般走查各 35 個、兩個校準各 16 個）。每個超連結均保留當次的原始資料。[逐次核讀輸出](results/verification.txt) · [完整機器核對表](results/audit.json)

| 執行 | 1400 × 900 | 390 × 844 | 原始資料 |
| --- | --- | --- | --- |
| Chrome 158.0.8127.88（normal） | [20／41 · `H7_BATCH_UI` · exit 1](results/normal-1400.json) | [20／41 · `H7_BATCH_UI` · exit 1](results/normal-390.json) | [原 ZIP](archives/normal.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304637) |
| Chrome for Testing 158.0.8127.36（reviewer-1） | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-1-1400.json) | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-1-390.json) | [原 ZIP](archives/reviewer-1.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304670) |
| Chrome for Testing 158.0.8127.36（reviewer-2） | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-2-1400.json) | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-2-390.json) | [原 ZIP](archives/reviewer-2.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304638) |
| Chrome for Testing 158.0.8127.36（reviewer-3） | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-3-1400.json) | [20／41 · `H7_BATCH_UI` · exit 1](results/reviewer-3-390.json) | [原 ZIP](archives/reviewer-3.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304634) |
| Chrome 158.0.8127.88（calibration） | [2／41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](results/calibration-1400.json) | [2／41 · `H7_CALIBRATION_20MM_PER_UNIT` · exit 1](results/calibration-390.json) | [原 ZIP](archives/calibration.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304671) |

## 具名撤回

十八項每項各跑正常、撤回、還原三次。逐筆對照失敗測試名稱，並驗原 driver 還原。受測 driver SHA-256 為 `37b3d194b9f7f35819f366b3d34b19d280f65a1be35a8eb984017aa2b246a787`。[逐項原報](results/withdrawals.json) · [完整 stdout、stderr 與結束碼](archives/withdrawals.zip) · [工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47478114268/job/145542304429)

| 撤回 | 具名失敗斷言 | 正常／撤回／還原 |
| --- | --- | --- |
| H7R_W01_OMIT_DISCLOSURE | `H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK` | 0／1／0 |
| H7R_W02_ALWAYS_TOGGLE | `H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK` | 0／1／0 |
| H7R_W03_DOM_WRITE_INSTEAD_OF_CLICK | `H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK` | 0／1／0 |
| H7R_W04_DISCONNECT_CALIBRATION | `H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK` | 0／1／0 |
| H7R_W05_CACHE_DISCLOSURE_ACROSS_REDRAW | `H7_BROWSER_REFERENCE_FIT_REOPENS_AFTER_INSPECTOR_REBUILD` | 0／1／0 |
| H7R_W06_OMIT_SHARED_ROOM_MODE | `H7_BROWSER_REFERENCE_FIT_ON_A_SHARED_ROOM` | 0／1／0 |
| H7R_W07_KEEP_CANDIDATES_MODE | `H7_BROWSER_REFERENCE_FIT_ON_A_SHARED_ROOM` | 0／1／0 |
| H7R_W08_OMIT_OBJECT_CANVAS_FIT | `H7_BROWSER_FITS_THE_OBJECT_CANVAS_BEFORE_SELECTING_A_ROOM_CARD` | 0／1／0 |
| H7R_W09_REPORT_THE_FIRST_TRANSIENT_BODY_HIT | `H7_BROWSER_RECHECKS_A_VISIBLE_LESSON_AFTER_A_BODY_HIT` | 0／1／0 |
| H7R_W10_COMPARE_JSON_KEY_ORDER | `H7_BROWSER_COMPARES_NATIVE_JSON_FIELDS_INDEPENDENTLY_OF_KEY_ORDER` | 0／1／0 |
| H7R_W11_DISCONNECT_HORIZONTAL_WHEEL | `H7_BROWSER_SCROLLS_A_CLIPPED_FACE_TOOLBAR_WITH_A_REAL_HORIZONTAL_WHEEL` | 0／1／0 |
| H7R_W12_OMIT_MOBILE_OBJECT_LIST | `H7_BROWSER_USES_THE_OBJECT_LIST_WHEN_A_SELECTION_SHEET_COVERS_CARDS` | 0／1／0 |
| H7R_W13_LIMIT_LONG_PANEL_TO_FIXED_WHEEL | `H7_BROWSER_REACHES_CONFIRM_BELOW_A_LONG_NATIVE_COMPARISON` | 0／1／0 |
| H7R_W14_IGNORE_PARAMETER_LESSON | `H7_BROWSER_DISMISSES_THE_PARAMETER_GRID_LESSON_BEFORE_PREVIEW` | 0／1／0 |
| H7R_W15_SKIP_ROOM_TRANSACTION | `H7_ADAPTER_BACK_WAITS_FOR_COMMIT_AND_THE_EXPECTED_PARENT` | 0／1／0 |
| H7R_W16_BLAME_PRODUCT_FOR_STALLED_NAVIGATION | `H7_ADAPTER_STALLED_BACK_IS_HARNESS_FAILURE` | 0／1／0 |
| H7R_W17_BLAME_PRODUCT_FOR_MISSING_GENERIC_CONTROL | `H7_ADAPTER_MISSING_GENERIC_SELECTOR_IS_HARNESS_FAILURE` | 0／1／0 |
| H7R_W18_ATTRIBUTE_UNREVIEWED_PRODUCT | `H7_ADAPTER_BATCH_GAP_REQUIRES_AUDITED_PRODUCT_AND_ABSENT_ENTRY` | 0／1／0 |

## 真 main 重走

合併後可用同一個載具重走。以 `python -B h7-merged-main.py --plan` 唯讀核實真正 main 已包含 #546；觸發方式見腳本的 `--help`。該輪實測待合併後另行記錄。[重走腳本原件](h7-merged-main.py)

## 採入前的合流對照

此版本的差異全部在官方證據目錄 mutations。產品、測具、原 CI 裁判的 Git 樹逐項相符，本索引內各工作仍重新執行在本頁列出的 SHA。[完整樹比對](results/evidence-only-tree.json) · [採入前的六份原件](https://github.com/ZhiQiYang/geometry-axiom/blob/f8658e8d6cf12d6b096403f568189fb08fb74a49/README.md)

完整突變工作十項均成功，本次採入 78 筆、保留 74 筆，最終 152 筆 strict=0、stale=0。原始工作已驗突變執行檔 bytes，採入時的 freshness 核對未重新執行二進位。架構原收據已吻合，採納範圍僅 158 個突變證據檔。[原始完整工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473936469) · [採入工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477437093) · [採入紀錄](results/mutation-adopt.json) · [突變核對](results/mutation-check.json) · [架構核對](results/architecture-check.json) · [採納檔案](results/paths.json)
