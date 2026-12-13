# X5 的 G 原件最小測試集合

本目錄只供測試；產品不得匯入。`obstacle_oracle.py`、`obstacle_check.py`、
`fixtures.py` 是 issue #205 G 原件，重新由索引指定十則 base64 留言取回，
整包及全部檔案核 SHA256 後逐位元組複製，未修改其內容或既有 pin。
來源、原 archive 路徑及 SHA256 見 `provenance.json`。

建構器仍讀 repo 既有的
`geometry-core/framing-template/oracle/framing_oracle.py`，固定 SHA256
`7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359`。
這個依賴已在 repo，不需外部暫存目錄、不另複製或修改。獨立 checker 不匯入
建構器、舊 oracle 或任何產品 helper。標準 Python 3.10 以上即可。

```sh
python -B tests/r03_rc_column_oracle/reference_adapter.py --case column_independent --out column.json
python -B tests/r03_rc_column_oracle/obstacle_check.py
```

新 `reference_adapter.evaluate(case, repo_root)` 只核來源、呼叫兩份原件，
合成 `geometry_ok`／`conflict`／`checker_rejected`；不實作排骨。新 helper
不接受 ordinary hole；原樣 fixture 檔仍保留完整歷史內容，不能因檔中有普通孔
就宣稱本片核可或實作普通孔。

`geometry_ok` 只指研究幾何。原生 D7 引用、DAG、完整 World、容量、交易、
preview／cancel／confirm、保存冷開和 Chromium 要另驗。`reference_verdict`
仍保留 `buildable`／`core_limited` 等原分類，禁止把後者當可確認。

本目錄不帶歷史 receipts、不帶舊掃描結果。所有 X5 輸出均由當次原件重跑。
