# L3 合併就緒報告

本工具只報告可機械核對的事實，**不授予合併許可、不取代任何既有守門**。`observed` 表示完成所列觀察，不是產品測試通過或 PR 可合併。新增 workflow 不應設為 required check；若日後要阻擋合併，須另案決定確定性拒絕條件與缺資料的處理方式。

開發基底：`43d7e01f98515d894cbd3a539391efcb0cc51e7c`。對應 issue #536 的 L3。這是流程基建，不提高產品需求的 L0–L5 層級；沒有新增 native suite、canvas 段、正式收據或成本。

## 執行與信任邊界

`merge-readiness.yml` 在目標為 main 的 PR 開啟、重開、推送、編輯內文或轉為 ready 時執行。分析與摘要分別在兩個唯讀 runner 上執行。兩者只執行 `pull_request_target` 所取的可信 main 工具，不執行 PR 提供的 workflow 或宿主程式。

收集器重新讀 PR、main、GitHub 合流 commit，從 API 與真 Git 雙重核對完整 base/head、父提交順序及 merge tree。差異是 **main → 合流樹**。衝突、merge ref 不可得、身分不符、API 截斷或歷史不完整，都保留診斷並標示「未驗」。

報告包含 schema、`advisory: true`、repo、PR 號、完整 base/head/main/merge/tree、內文摘要雜湊、逐檔差異、七類檢查與限制。每項發現含穩定 code、路徑、可得行號、說明與證據。

| 狀態 | 意義 |
|---|---|
| `observed` | 在明定的機械邊界內完成觀察，不是合併通行證 |
| `needs_review` | 有具體差異，須確認意圖與授權 |
| `unverified` | 資料、工具、執行或可信來源不足，不代表沒問題 |
| `not_applicable` | 本次沒有此類變更或宣稱 |

## 七類檢查

| 類別 | 自動取得的事實 | 仍需人判斷或實跑 |
|---|---|---|
| scope | 公理、`.github/`、閱讀器變更；逐檔宣告差集 | 標題和理由是否相符、使用者核可 |
| guards | 舊守門行刪改、靜態斷言位置減少、JSON 上限增加／計數減少、golden/pin/skip/突變/retired/equivalent 差異 | 動態斷言數、語意是否變弱；不把新增普通斷言算成放寬 |
| derived | 固定歷史檔變更；原工具命令、結束碼、輸出 bytes/hash | 收據執行歷史；validated 不能冒充 reproduced |
| claims | 完整 base/head、檔數、suite expected 與合流樹登錄比對；正文的明確 SHA 標籤 | 自由文字的歷史敘述、實跑宣稱；expected 不等於本次通過 |
| stack | 在途 PR 舊提交已包含而新 head 未包含；main 改動覆回祖先 blob／不存在狀態；舊區塊再現 | force-push 消失歷史、cherry-pick／部分語意回歸；回退是否有意 |
| withdrawals | 每條入口存在、形狀可執行、具名斷言出現 | 不執行 PR 自訂命令；真正 0/1/0、首錯與原始輸出須另驗 |
| decisions | main 鎖定區段及其明列路徑被觸及；子標題繼承鎖定 | 間接語意、使用者核可；刪鎖記不會使檢查失效 |

守門辨識是保守差異索引，不是完備的語意分析。非 UTF-8、非一般檔案或超過 16 MiB 時明列缺口；全部 blob 讀取共限 32 MiB，差異檔數限 1,000。單檔額度容納基底約 7.6 MB 的正典閱讀器。舊區塊比對若行數乘積超過 2,000,000，保留完整 blob 回退檢查，區塊部分未驗。超限不當成零發現；沒有發現也不證明所有斷言等價或所有決策不受影響。

## PR 內文的可機讀宣告

放且只放一個 `merge-readiness` 區塊。以下 SHA 是欄位範例，須換成真正完整 SHA；files 列 main → 合流樹每個檔案及理由。

````text
```merge-readiness
{
  "schema": "geometry-merge-readiness-declaration/1",
  "base": "0000000000000000000000000000000000000000",
  "head": "1111111111111111111111111111111111111111",
  "files": [{"path": "tests/example.py", "reason": "新增契約正反案例"}],
  "file_count": 1,
  "tests": [{"suite": "example", "expected": 2}],
  "withdrawals": [{"id": "W1", "entrypoint": "tests/example.py", "argv": ["Example.test_contract"], "assertion": "EXAMPLE_CONTRACT"}],
  "decisions": []
}
```
````

tests.expected 可以填登錄的完整 expected 物件；整數則與其中 count 比對。未登錄的基建測試不要編造 suite 或正式 census：正文附真命令與輸出，tests 留空即可。withdrawals.argv 只顯示，不進 shell 或被執行。decisions 是作者揭露欄位，不覆蓋可信 main 的鎖定狀態。缺宣告、重複鍵、NaN、重複區塊或形狀錯誤，不算完整通過。

## 衍生產物的重現

probe 用可信工具制定的固定命令，候選資料來自 Git objects。容器不掛宿主 repo、token、Docker socket 或可寫宿主執行路徑；無網路、唯讀根檔案系統、非 root、無 capabilities，並設 CPU、記憶體、程序數、時間及輸出大小上限。PR 不能選命令、映像或掛載。

對應衍生物有改動、工具來源閉包與可信 base 相同，才嘗試重現。程式檔、可執行 entry 或閱讀器執行腳本有改動，會保守停止自動認證。作者自改的產生器不能替自己的輸出背書。

CI 的 bare repo 採 partial clone。probe 會對唯一固定的本 repo 公開 HTTPS remote 匿名批次取得必要 blobs，在全新無設定的暫存 bare repo 限制 OID 數、時間、磁碟與記憶體，核對 type／size／hash 後才匯入物件快取。沒有逐檔無界 lazy fetch，也不執行下載的程式。`--offline` 可明確禁止這一步。取不到、超出範圍或包含未補齊的額外 include 都逐組未驗。預檢與整體 probe 內部界線為 38／260 秒，保留外層 45／300 秒收尾空間。

閱讀器用原同步工具產生，再以 --check 與原閱讀器測試核對；輸出 bytes/hash 須等於合流樹。大型 repo 以明列依賴的薄快照供閱讀器使用：保留真 commit/tree 身分，只還原選定 blobs；缺資料即失敗／未驗，不拿空檔代替。其他組若超過完整快照資源上限，逐組未驗，不阻擋閱讀器組。

native 登錄、mutation、architecture evidence 使用現有正式驗證入口。驗證現有材料成功只記 validated；沒有重新測試、量測成本或證明 GitHub run 來源，相關項目仍未驗。需要認證或網路的資料，不以離線成功掩蓋。沒有必要重現的 PR 不建 Docker 映像。

## 本機入口

Python 程式只用標準函式庫，另需 Git；隔離重現需 Docker 與釘選映像中的 Python、Node、Git。由 repo 根執行：

```sh
python3 -I .github/scripts/test_merge_readiness.py
python3 -I .github/scripts/test_merge_readiness_ci.py
python3 -I .github/scripts/test_merge_readiness_probe.py
```

單獨檢查器的參數如下，SHA 佔位值須換成完整實值：

```sh
python3 -I .github/scripts/merge_readiness.py \
  --repo /path/to/bare-repo --base BASE_FULL_SHA --head HEAD_FULL_SHA \
  --merge MERGE_FULL_SHA --metadata metadata.json --probes probes.json \
  --out report.json --summary report.md
```

metadata.json 由 CI 工具 prepare 產生，綁定真 PR／Git 身分；probes.json 由同套可信工具 probe 產生。手動提供來源不明 JSON 只算本地診斷，不當成 CI 證明。沒有 probe 時可省略 --probes，衍生物會列未驗。

## CI 摘要與首次採用

在 Actions 的「Merge readiness report」run summary 讀人用摘要。同一 run/attempt 的 artifact 保存完整 JSON、命令與原始輸出，超過摘要長度的項目可在 artifact 查閱。

摘要重新取得 main、head、合流樹及標題／內文摘要，並標示已過期的報告；每份都列出執行時的完整 SHA 與 run/attempt。新推送會有獨立報告。自動新增或更新 PR 留言的設計仍待使用者核可。

首次部署由可信 main 啟動；待審 PR 的測試收據及真正部署後的 Actions／Docker 證據分開核對。

另見 MERGE-READINESS-SECURITY.md。提示詞修訂稿另附文字，未修改既有 `.github/prompts/adversarial-review.md`。
