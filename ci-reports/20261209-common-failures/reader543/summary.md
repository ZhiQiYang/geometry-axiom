# PR #543 native6：H1 閱讀器追溯產物過期

## 結論

固定原 head `8f521106d7782731e9beff7fb9c03ffe2e7f0c62` 的 `py:test_axiom_reader`，原 53 項已實際重現 **44 passed／9 failed／0 skipped**，與自然 CI 的全部九個失敗名稱相同。使用原本未改的 `geometry-guide/sync_axiom_reader.py` 重建唯一 HTML 後，原 53 項 **53 passed／0 failed／0 skipped，exit 0**。分類為 b：H1 已變更原始碼的可追溯函式，但生成的閱讀器仍停在 main 版本。

本修正只有 `geometry-guide/公理層-閱讀器.html`，新 Git blob **`9d61088b91abf1c161e37d43ec0e4e0e18f2a767`**。公理層.md、白話原件、生成器、matrix、產品程式與測具均未修改。

## 原 CI 證據

[native6 job 147419991813](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419991813) L250：正式 ME `strict_exit: 0`、stale 0；L338：reader 53 測、44 過、9 失敗。首失敗 L436：

```text
2026-12-08T11:53:23.1904139Z     - test_axiom_reader.CanonicalReader.test_color_contract_allows_unrelated_properties_and_untracked_selectors [failure] AssertionError: '<!do[338979 chars]code> <code title="current_geometry.c · scene_[5301893 chars]tml>' != '<!do[338979 chars]code></div><div class="trace-row"><b
```

job 摘要只顯示前八筆，完整 [native-logs-6 原 artifact 16165495341](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/artifacts/16165495341) 已下載並核 ZIP SHA256 `687f9d48450d3878c074d9b425c686576233b3b039e392efc3fa76dc463f0846`。第九筆是 `test_trace_titles_use_path_and_function_only`。全部失敗是舊 HTML 與現行來源的追溯列不相符，不是收據缺失或 timeout。

## 完整生成差異

| 條文追溯列 | 現行 H1 來源導出的變化 | 字元差／UTF-8 bytes 差 |
| --- | --- | --- |
| D6 | 加入 `current_geometry.c · scene_guide_capacity_error`；H1 新函式包含既有 D6 診斷文字 | +96／+97 |
| D6a | `reference_quantity_raw` 更新為 `reference_geometry_quantity_raw`，title 與顯示名各一處 | +18／+18 |
| D9 | 依現行 parser 的函式歸屬與排序，`reference_dump_guide` 更新為 `reference_dump_id_compare`，title 與顯示名各一處 | +10／+10 |
| 合計 | 僅三個 trace 列；沒有其他 diff hunk | **+124 字元／+125 bytes** |

原 HTML 7,628,926 bytes，新 HTML 7,629,051 bytes。初步看首差時曾把 124 字元誤稱 bytes；這裡以原檔實際 UTF-8 bytes 為準。不是只有一個 D6 tag，完整修正保留官方生成器導出的三處既有來源連結。

main `16f64b6`、原 #543 `8f52110`、對照 #570 `fd68f19` 的整個 geometry-guide tree 都是 `631deb582610729e68cf1674cd2f68bbcb8333d9`；#570 並沒有已完成的同項 reader 修正可採用。H1 的 current_geometry.c 與 references.inc 分別已變成 `ee6277ab1bbb6f2de444420b88f671e5de0fc1e5`、`72ed0ea8523aa89a5fe7d5ca402376fb53107650`，所以只在 H1 相符分支重建產物。

## 原套件紅 → 綠

| 階段 | 原套件結果 | 原限制與時間 |
| --- | --- | --- |
| 原 head baseline | 53 run，44 passed，9 failed，0 skipped；exit 1 | 原 timeout 1200 秒；214.574 秒 |
| 原官方生成器 | exit 0；five_asserts、independent_ssot、source_sections 等全部 pass | 4.656 秒 |
| P | 53 run，53 passed，0 failed，0 skipped；exit 0 | 原 timeout 1200 秒；218.820 秒 |

執行日期：2026-12-08；台北 baseline 20:11:27–20:15:02，P 20:15:58–20:19:37。Python 3.12.16。沿用 registry 原 command，只加 runner 已支援的 JSON／log 輸出參數；expected count 53、suite needs=[]、測試內容與時限均未改。

```sh
python3 -B tests/_unittest_runner.py tests/test_axiom_reader.py --json-out /path/to/result.json --log /path/to/result.log
python3 -B geometry-guide/sync_axiom_reader.py
```

388 份 reader 相依來源、場景與見證檔均按固定 head 的 Git blob SHA 核對。P 完成後再核，這個來源集合中唯一變動是 HTML。已先完成的 HTTP fixture P 位於 reader closure 之外，本輪沒有再改。以下原件保持一致：

- 公理層.md：`3d30411cc29bd7d0b86a82bcb62d3639388f89bc`
- 生成器：`69a09fdede84f778eab6cbb818a08db45e42abaf`
- matrix：`0eec6db26a6200e678214a0d0910866e9c076439`
- 原 53 項測具：`87b68697d4a81639c087fb17b4fccef082cf9591`

root 將此單檔 P 接到既有 `codex/claude/h1-capacity128-20261202-fix-20261209`，原 claude ref 保持不動。本證據是原套件的局部紅綠，不表示原 PR 全部 CI 已轉綠；其他 job 新露出的失敗另行處理。
