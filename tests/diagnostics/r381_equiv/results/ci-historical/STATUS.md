# 歷史證據：不再作目前 active cost

本目錄原名 `results/ci/`，保存 run `48030274002`、head
`1da3b15470f94b402294be0bf657057688521713` 的官方原件與當時導入紀錄。
原檔案 bytes 保持不變；其中路徑、當時 source-binding 結果與「採入」敘述都屬於當時快照。

之後 `tests/test_geo381_key_exact.py` 改成完整 gzip 保存後解壓逐 byte 比較，其測試 bytes 已改。
原測試 SHA `a5fc9eda…` 不再符合目前定義，因此舊成本收據不能繼續作 active cost。

目前正式來源是 `../ci-current/`：run `48034518962`、measurement head
`41e0a8e4de2f817e3e93a218c7fd9432a17fd4ab`，新測試 SHA `c6138e85…`。
原 receipt `c6aa7262…` 保留為不可改寫的歷史；成本 pointer 已改指新 receipt `405ec385…`。

目錄搬移只區分歷史與目前證據，沒有重寫任何官方 report、API、ZIP、原 count 或原 elapsed。
