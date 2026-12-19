# R09b S2：永久載體與可重播保存

基底 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`，依序承接 #466
`628e1f67713873d5ba9e6e0f405ee12b21b6065d` 與 #484
`92be74e4eae9ab18245463152e445bd311f13fec`。工程格式依 issue #44
留言 7243666022 的 S2 設計；不改公理或鎖定決定。

`model_carrier_store.materialize` 只產生完整資料候選，不持有活 World、
確認 token、dirty、undo/redo 游標或 App 世代。S3 宿主原子提交與 S4
清單 UI 尚未實作。重開只重播資料，不重執行過去的同意。

正式模型 `geometry-saved-space-model/1` 的 `input.uses` 是唯一使用清單。
每列包含 carrierId、placement_id、orientation、purpose。高水位不超過
`9007199254740991`。首次實際變更從 legacy 暫態標籤配 c:1 起的正式鍵；
新增須明示 new: 標籤。保留、重排、改指保留鍵；刪除後不得重用已刪鍵。
失敗不改原件或配號器；純 no-op 回傳完整原紀錄，不遷移、不加足跡。

來源引用採 `model-source-identity/2`，projectId 與逐列根必須對應正式
使用清單。帳未啟用時記號維持 null、原因 ledger-inactive，不暗啟用帳。
來源專案未知時不推定延續；明選建立新引用不改寫舊 unknown 等事實。

每步 `manual-carrier-decision/1` 保存完整裸前像、包含此前全部 history
的前像 SHA-256、當時舊紀錄專案、本次專案、完整 sourceScene、全部舊列
標籤、明選、包含被刪列的 comparison、完整裸後像。使用線性前綴重建
完整前像，避免遞迴 history。相鄰前後像及現行紀錄只允許顯示名稱不同。

Python 每步重叫 D1/D2 與真原生 producer，核 I70、R57、固定來源、幾何、
配號與完整後像。JS 驗閉合欄位、對應、配號、沿革、前像 hash，再將去除
metadata 的投影交既有 ProjectStore 幾何驗證。JS 不解析新 DSL，也不
宣稱原生重播。`ProjectStore.spaceModelGeometryRecord` 是正式投影入口。

共享 `geometry-canvas/20`，profile/carrier 各自守門；profile 仍需
section-profile/1。carrier 需 model-carrier-edit/1、source-reassociation/1
兩項專案能力，不能冒充 native 能力。格式及能力計算含 nested scenario。
與 R13 同存時採 /21（房間與 RC 同一附件、同一能力，I63c），仍須保留兩項 carrier 能力。
舊檔原樣保存不升版；明示 /20、/21 卻缺能力時，正規化不能偷偷補回。
一般開檔與本機恢復在替換目前 World 或寫歷史前，都重播完整 carrier
足跡。原幾何驗證入口只接去除 metadata 的投影；完整見證另交 Python。
內嵌方案也沿同一條完整驗證路徑，不將兩項專案能力混入 native 廣告。

範圍為普通 faces 1–16 列、無障礙物；owned、plan 與其他未支援來源仍拒絕。
來源 1 MiB、完整模型 8 MiB、沿革 64 步，保留原時限；超限整筆拒絕。

新增 Python 16 條及 Node 12 條 T，兩套以官方 initializer 登錄。真原生
夾具可由 `python -B tests/test_r09b_carrier_store.py --fixture-output PATH`
產出。正式 census、成本、ME/AE、架構及衍生證據須在最終樹重新量測；
不攜入舊 head 的量測。Chromium 1400/390 與正常入口冷開本片未實跑。
