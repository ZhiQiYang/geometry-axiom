# 追加既有測試實突變盤點

這裡沒有新增回歸測試或修改產品；僅對既有真模組套件量測單點突變。
基底與各條文 LF 行、唯一替換字串、來源／突變 SHA256、命令、原始 stdout/stderr 均在 `results.json` 與各 `Exx/mutation.json`。
綠燈只限於表列套件，不代表全倉庫的任何測試皆不會失敗；每筆亦已再跑未突變原件，確認回復基準。

| 案例 | 條文 | 被改壞的實作 | 既有基準 | 同套件突變後 | 證據結論 |
|---|---|---|---|---|---|
| E01 | D56 | 工程草稿數字字串 6.00 正規化為 6 | 27 綠、2 未執行 | 4 個具名失敗 | 原樣字串保存已守住 |
| E02 | I36 | 寫出專案時清掉工程草稿 data | 27 綠、2 未執行 | 3 個具名失敗 | 工程草稿保存已守住 |
| E03 | I41 | 復原時把組構草稿改為空清單 | 91 綠 | 5 個具名失敗 | 組構編輯區歷史已守住 |
| E04 | D⟨FT1⟩ | 建立配方忽略明示 defaults，使用內建 DEFAULTS | 50 綠 | 50 綠 | **尚未補的靜默改值缺口** |
| E05 | I⟨FT1⟩ | Session 接受 supportComplete=false 候選 | 50 綠 | FT_H20 具名斷言失敗 | 主機候選完整性守門已守住 |
| E06 | R⟨FT1⟩ | 已知版本 policyFingerprint 不符仍准入 | 50 綠 | 5 個具名失敗 | 配方指紋守門已守住 |

E01/E02 的兩個未執行項目是既有套件明示要求真 native service / bridge 的環境門檻；本次不把略過當成功。
E05 使用真正的 Session 狀態機、附件與專案歷史，transport 由既有測試控制。此結果證明 Session 拒絕不完整候選，不能擴張成原生生成器完整性已驗證。

## E04 仍未補的缺口

`geometry-web/framing-recipes.js` 的 `create` 接收自訂字面預設；現有測試都仍放行「忽略傳入預設」的單點突變。
另外執行真 `create('probe', '自訂板寬', {...F.DEFAULTS, panelWidth:1000})` 以確認突變非等價：
原件保存 1000，突變保存 915。這是數值觀測的診斷，沒有增加測試或把觀測冒充驗收。
原始輸出與精確指令在 `E04/semantic-baseline.*`、`E04/semantic-mutant.*` 及該 mutation.json。
建議後續回歸以固定的獨立 literal 期望驗明示板寬與完整 ZIP 重開；此輪依工作分配留為缺口。

## 交給 native 盤點的四個候選

`native-candidates.json` 備妥 D12/I14/R1/R5 的唯一原碼字串、雜湊與既有真 bridge oracle；本檔仍標示 `prepared_not_executed`。
它本身不是已跑證據；若主盤點已執行，請引用主盤點的正式 raw/log 結果。
R1 特別使用目前 `workspace_view_bridge.inc` 的 painter hit 路徑及 `KILLER[painter_timber]`，不拿 JavaScript mock 代替原生拾取。

D51c 的高度／構件補資料模板，在本次檢查的 `geometry-web` / `geometry-templates` JavaScript 正式模組中未定位到完整對應入口，故未製作任意相似邏輯的替代突變；狀態是 **未確認**。

## 第二批 native 代表突變

`native-second.json` 共 36 筆，可交由本次新增的 `run_scoped_native.py` 在私有來源副本編譯實際 bridge，再執行 manifest 指定的既有 Python assertions。
`build_native_second.py` 可從目前 repo 的產品原件、公理及既有 mutation definitions 重建此檔；它只驗唯一替換錨點、測試方法存在性和雜湊，不執行產品，不產生紅綠判決。
`native-second-tail.json` 是後追加的 8 筆子集，僅方便已開始前 28 筆的工作銜接，不是另一批不同證據。

| 領域 | 代表條文 |
|---|---|
| 版本、來源、網格、參數 | D26、D27、D28、D30、D31、I34、I35、I37、I39、R31、R32、R33 |
| 組構規則、綁定及生成 | D32、D33、D34、I40、I42、R34、R35 |
| 斷面與預覽 | D35、D39、I50、R37、R39、R40 |
| 完成面、試排及正式建立 | D41、D42、D43、D45、I52、I53、I54、I55、I56、I57、R41、R42、R43、R44、R45、R46 |

同一精確錯誤同時對應另一條的情況，列於 `also_clauses`；它不能擴張成兩條全文均已驗證。
其中 assembly 的 3 筆、PF3 的 2 筆、SPM33 與 PF6 的 3 筆直接沿用既有 mutation definition。
I38 留給主盤點既有 M62 等參數身分突變，不在此重複建立候選。

**這些檔案是待實跑的候選，不是實測收據。** 主盤點執行後須引用其原始輸出與判決；編譯失敗、測試跳過、橋接程序崩潰、環境錯誤都不能算測試抓到違規。
若突變後仍綠，仍須查明實際故障是否被其他產品驗證層阻止；被冗餘守門攔下或不再執行的路徑不能直接算測試缺口。
D39 只取 native 未定位預覽不得標示世界座標；R39 只取 native 成員範圍必須正確。
完整 D24 模型的世界／局部域隔離及參考包絡不計材料量，仍分別是既有 model-only SPM40／SPM37 的另一個可測子句，不能由前述 native 輸出結果推論。

## 重跑

```sh
python3 tests/diagnostics/axiom-gaps/persistence/audit-extra/run.py
```

可在命令後指定 `E01 E02 ...`。每次只在獨立 Node 子行程的真載入位置替換一個語句，不改共享產品原件，也不覆寫原有 78 筆正式突變收據。
