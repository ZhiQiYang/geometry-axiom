# D57 排序斷言修正前的歷史版本

此目錄完整保留原測試 bytes、產品來源 bytes、原 drafts-results.json、三個對應 raw 目錄及精確突變定義。所有原件檔案雜湊見 archive.json。

原 D57 額外要求 Map 迭代鍵為 a-draft、z-draft；公理沒有唯一要求這個排序。現行測試移除此斷言，改比較 ID 集合，並保留逐筆身分及原始字串的固定 literal oracle。

本目錄不由 coverage-map 或彙總器載入，不算新的缺口，也不算現行新增守備。歷史 JSON 中的命令與 directory 是當時原值，未重寫；同名 raw 的封存副本在本目錄 raw/。首次正式 suite 收據對應舊測試 hash，不能採入到修正後測試版本。
