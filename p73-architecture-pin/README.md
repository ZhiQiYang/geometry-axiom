# P73 驗收測具的架構排除雜湊

#560 在公開 head `17213e6a65d978ffbd9158d5b558ed8c61d76215` 的正式架構檢查指向 `geometry-web/uiux_review_test.js` 的 LF 雜湊。兩次 P73 提交都只改這個 CDP 測具，先記錄空白網格首屏，再透過原有的鍵盤操作輸入文字，核對三個寬度的草稿保存。在來源清單搜尋測具名稱得到零項產品引用，`geometry-web/cdp_test.js` 的 `require('./uiux_review_test.js')` 是驗收入口。[兩次提交的完整檔案差異](two-commit-diffs.json) · [雲端來源審核](47078593739/audit.json)

候選 `420250c9a3d924f2b3c787942b1b28ea97f4568a` 直接從上述 head 產生。唯一一行差異是該檔的排除項 `entry.sha256`，從 `735122184318cd1ca6f0c4af87d7bea068741ef638240b65f93962f3e9a3cd47` 更新為 `738a6fbd1f09e0294a5e2654c777902254ad385fe0df33ba3d392d2c435c17b8`。候選與父節點的 fragment 均經原 `fragment_manifest_files` 回算，得到相同原始位元組。[單行差異](47078593739/one-pin.diff)

| 原始 scanner 執行狀態 | 結束碼 | 結果 |
|---|---:|---|
| 候選 | 0 | 374 個來源、864 條相依邊，零診斷。[原始 JSON](47078593739/fixed-green.json) |
| 只把單一 fragment 換回父節點原始位元組 | 1 | 唯一診斷指向 `geometry-web/uiux_review_test.js:1`，`EXCLUSION_DIGEST: immutable lf digest is absent or mismatched`。[原始 JSON](47078593739/withdrawn-old-pin.json) |
| 還原候選的原始位元組 | 0 | Git 工作樹乾淨，完整 scanner JSON 與第一次相同。[原始 JSON](47078593739/restored-green.json) |

外部載具第一輪漏計原診斷的兩個空欄位 `direction` 與 `chain`，當時已記錄原 scanner 的 0、1 兩個結束碼。第二輪比對完整診斷並驗證還原。正式 Architecture evidence 另跑原三命令及原件打包。[第一輪外部執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47077968665) · [完整撤回與還原](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47078593739) · [正式 Architecture evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47077694830) · [原始失敗](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47073068565) · [四份官方 ZIP 與各檔 SHA-256](artifacts.json)
