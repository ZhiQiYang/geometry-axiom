# L1 人工測試與收據核對

先照 [人工進件說明](PATCH-INTAKE.md) 核對來源並匯出。由操作者從原索引另外取得留言 body 的原始 UTF-8 bytes，核對留言作者、ID 與基底的完整 commit SHA。索引、工作 repo、匯出目錄及結果目錄各自保管。索引檔儲存 GitHub API 回傳的 body 字串，不含額外換行或整個 JSON 回應。

以下由已審閱的 controller checkout 執行。REPO 是含 base commit Git 物件的本機 repository。每個步驟重新套用受雜湊約束的補丁，在私有 Git metadata 重建樹，並核對該樹 registry 宣告的測試入口、needs、timeout。撤回階段重算原檔、唯一替換、改後 tree 與還原 tree。

```sh
python3 -I .github/scripts/intake_manual_tests.py verify \
  --repo "$REPO" --export "$EXPORT" --index-body "$INDEX_BODY" \
  --index-id "$INDEX_ID" --base-sha "$BASE_SHA" --results "$RESULTS"
```

`verify` 逐筆重播既有人工收據。若持有原 L1-02-P 的 `geometry-patch-intake-receipt/1`、`bundle.json` 與 `raw/` 原件，同一組參數可用 `verify-original` 直接重播。兩個入口可離線使用，僅需 Python、Git、可信 controller 及這些檔案。核對通過表示登記的輸出與重新判讀結果一致。執行者身分、hosted job 與發行權限要由其獨立來源認證。

### 人工執行

已在核准的隔離 runner 取得原 L1 收據時可直接用上述 `verify-original`。要在已備妥的 **Linux rootless Podman** 上重跑人工個案，用 `run` 加上 `--image-id sha256:<本機已審閱映像的完整 ID>`，並將 `--results` 指向尚不存在的目錄。這個可選入口讓一般帳戶在獨立環境執行已審閱的候選，不需要調整宿主帳戶、網路規則或 GitHub 權限。入口只可選已載入的映像。

容器啟動需要映像內的 `/usr/bin/env` 與 `/usr/bin/python3`。Node、canvas 或 native needs 再由操作者預備對應 Node、Chrome、編譯工具等相依。固定模式為 `python-unittest`、`node-test`、`canvas-module`。執行環境使用唯讀候選樹、唯讀裁判檔、暫存目錄、非 root UID、無對外網路及固定資源限制。環境或建置失敗、逾時、跳過及空 suite 都不構成具名紅點。無法使用唯讀候選樹的工作需沿用原核准 runner。

`run` 對每個檢查產生 `raw/NNNNN.stdout` 及 `raw/NNNNN.stderr`，通過全部檢查才寫出 `receipt.json` 並重新讀入驗證。中止時保留已捕捉的原始輸出，重試時另取新結果目錄。原稽核收據的 `test_status: unrun` 保留，新增的 `manual-results` 獨立記錄。常規單元測試使用固定的無害輸入，人工容器的實跑收據另外標示映像 ID。

原裁判與設計來源見 [L1-02-T](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7324879151)、[L1-02-P](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7324965753) 及 [L1 總索引](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7325537052)。
