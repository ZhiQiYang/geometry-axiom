# 持久化與裁切：實際突變缺口

基底：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。

本輪保留 **12 個突變，11 條不同條文**：P01–P11 的 11 個 JavaScript 案例，加上 I66 的真 native 匯入案例。
D59 有格式與最大合法序號兩個不同案例，不把它算成兩條。原 P12/I58 已列後續缺口，優先納入會靜默錯配材料內容的 I66。
每筆先對 `mutation.json` 列出的既有套件跑基準與突變，再對新增具名行為測試跑基準、同一突變及還原。
12 筆結果均為既有命令 `0 → 0`、新增測試 `0 → 1 → 0`；紅燈是對應測試的 `AssertionError`，不是編譯、語法、載入或執行環境失敗。
I66 額外沿用主盤點對全部 18 個 DefinitionImport／IdentityDefinitionImportMerge 方法的未突變、突變與還原原始綠燈證據。

**範圍限制：**既有綠燈只證明列出的套件沒有抓住該突變，不是「全倉庫任何測試都抓不到」的證明。
本組沒有執行完整 native/browser 矩陣，不以它取代倉庫正式 CI。原有 K1／native 突變收據未修改。
這些測試針對選定子句與實作路徑，不宣稱一個 mutant 守住條文的每一句話。

## 新增守門

| 突變 | 主條文 | 改壞的行為 | 風險 |
|---|---|---|---|
| P01 | D47 | 接受三個截面維度的原材宣告 | 寫入非法資料 |
| P02 | D48 | 接受負的餘料起端修整 | 寫入非法資料、可用長度被放大 |
| P03 | I59 | A/B 的同材料 id 不同版本被視為同材 | 靜默錯誤配料 |
| P04 | I60 | 不驗實際下刀數就匯出 | 靜默錯誤加工資訊 |
| P05 | R48 | 等可用長度餘料漏掉 key 次序 | 靜默改用不同實物 |
| P06 | D59 | 接受大寫配號區段 | 寫入非法身分引用 |
| P07 | D59 | 拒絕 `2^64−1` 合法記號 | 錯誤拒絕 |
| P08 | D62 | 同號 RC 柱／樑的身分鍵可混用 | 靜默錯誤來源關聯 |
| P09 | D52 | 基準改動把需重新關聯房間降成需複核 | 靜默寫錯身分狀態 |
| P10 | I63 | 同號邊界改動讓需重新關聯房間恢復可複核狀態 | 靜默寫錯身分狀態 |
| P11 | R51 | 圖頁指紋忽略旋轉 | 旋轉前後錨點錯用同一指紋 |
| GAP_I66_IMPORT_FINGERPRINT | I66 | 把來源 sharedwood@1 A=27 靜默共用為目標同版本 A=28 | 靜默錯誤來源關聯 |

各筆精確檔案／行號、`old`／`new`、條文 LF 行號、原件雜湊、被執行的命令與退出碼，見各 `Pxx/mutation.json` 及彙總 `results.json`。
原始輸出在同一目錄的 `existing-*.stdout/.stderr`、`new-*.stdout/.stderr`；共用基準輸出的位置由 `existing_baseline.directory` 指定。
I66 的索引是 `import-summary.json`，新測試原始輸出在 `import-new/GAP_I66_IMPORT_FINGERPRINT/`。
它對真 `definition-import-preview` 要求 `valid=false`、沒有 token、`IMPORT_FINGERPRINT` 指名衝突版本，而且當前 dump、revision、材料原封不動；沒有繼承或重跑既有測試類來假增測試數。

## 重跑

從倉庫根目錄執行：

```sh
node --test tests/integration/axiom_gaps_persistence.cjs
python tests/diagnostics/axiom-gaps/persistence/probe_candidates.py
python tests/diagnostics/axiom-gaps/persistence/run_new_mutations.py
python -m unittest tests.integration.axiom_gaps_import -v
```

`probe_candidates.py` 和 `run_new_mutations.py` 皆可附 `P01 P02 ...` 限定重跑。最後一步驗原始碼仍與突變前逐位元相同。
突變器在 Node 的真模組載入位置編譯單點替換後的產品來源，原檔名與 require 相依解析保持原樣；VM 原件讀取也使用相同突變。
它輸出 `MUTATION_LOADED`／`MUTATION_READ` 與突變來源雜湊，所有修改都只存在該子行程，不會改動共享產品工作檔。

I66 的一般 unittest 使用既有 `tests._bridge` 新鮮度驗證；須備有正式 bridge。獨立 native 突變可執行：

```sh
python tests/diagnostics/axiom-gaps/run_scoped_native.py --manifest tests/diagnostics/axiom-gaps/persistence/import-new-manifest.json --out /tmp/axiom-import-new-replay
```

`--out` 必須是尚未存在的目錄。此命令編譯私有原件與突變來源，跑同一新方法，最後還原來源再驗原件；它不是原有 78 筆正式突變帳的收據。

## 後續缺口：I58 的合法名稱上界

`deferred/P12/` 保留 I58「恰 96 UTF-8 bytes 名稱不得拒絕」的原始綠→紅證據，不計本輪 20 條。
它是已確認的錯誤拒絕缺口，不是無效測試、環境錯誤或原件缺陷；本輪按風險順序先納入 I66 靜默錯匯。
`measured-integration-test.source` 是當時被量測測試檔的逐位元組快照，與原 `new_test_sha256` 一致；`original-mutation.json` 留下原收據。
該舊命令指向當時的 integration 檔，不宣稱目前刪除 P12 後仍可原封重跑同一命令；可獨立執行 `deferred/P12/deferred-test.cjs` 作後續測試起點。

## 已存在的缺陷：候選修訂號被當作保存值

`geometry-web/room-candidate-draft.js` 的 `rowFromLive` 把執行期 `row.revision` 寫入 `draftRevision`；`validate` 亦強制該欄位存在。
正式 D53（LF 1052）列的持久資料不含此修訂號，且禁止保存執行期狀態。I65（LF 1974）規定值未變時不新增中繼資料復原步驟。
下列重現直接執行產品序列化函式：只改執行期修訂號 7→8，持久化列跟著變動。它沒有修改原始輸入、輪廓、尺寸或狀態。

```sh
node --test tests/diagnostics/axiom-gaps/persistence/known_d53_revision_defect.cjs
```

**目前 main 的預期結果是兩個測試紅。** 原始輸出見 `known-defect.stdout`、`known-defect.stderr`；不得改成 `expectedFailure`、略過或放寬斷言冒充完成。
這個診斷證明執行期修訂污染持久值；是否在真 App 的某條操作路徑實際多記一步歷史，本支線未查證。
本片未修改產品行為；此既有違規不算入上面的 12 個綠→紅新增守門。

## 已撤回的容量探測

最初的 D53／I65 容量案例使用了產品目前強制的 `draftRevision` 等欄位，並將整個保存值與輸入比較。
該做法會把上述既有違規當作預期，因此已自 integration 測試與 `results.json` 撤除，**不計入完成數**。
原始嘗試證據僅留在 `rejected-probes/` 以便追查，不能引用為條文已守住；P09／P10 現在改為表中的 D52／I63 真行為測試。
R51 案例僅驗法定 pagePin 的獨立雜湊計算，不使用產品目前違規的候選保存 fixture，也不據此宣稱完整 freshness 流程已覆蓋。
