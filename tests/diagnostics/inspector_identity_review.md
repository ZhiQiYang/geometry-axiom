# 檢查器差異的可重現診斷

這三個工具只產生分析原件，不參與 inspector 的 producer 清單、測試登錄或 CI 守門。原始精確比較器、測試期待值與退出碼均不變；identity-review 的 acceptance 永遠是 false。分析程式完成並退出 0 只表示報告已產生，不表示原始精確比較通過。

## 交付檔案

- classify_identity_differences.py：原 v2 註記器 bytes 保持不變，SHA256 fc008f1ee355339c9ce434a2afc302063a49bc286193742237cc20953d316d06。
- compare_census_evidence.py：以完整 manifest 執行所有共來源 run；candidate 模式要求 before/after driver hashes 一致。
- inspector_identity_review_controls.py：原五項具名控制仍為兩正、三負；只將 scratch helper 路徑改為可明確指定的原件，legacy v1 反例可選擇重播。

## 操作界線

請先依原 artifact 的 SHA256 與來源清單驗證原件；這些分析工具不能代替原 pane verifier 或 product-source fingerprint。每次指定新的空輸出目錄。原始 JSON 不刪 token、不改字串、不抹除 value 或 label。

全檔一致映射只從同窗格同欄位的 SELECT 值建立候選，要求 value 與第一個 selected.value 一致、選取 label 清單一致、UUID 之外的 prefix/version/語法不變。再把所有可比較字串中的 UUID 納入完整 token 集合、固定點約束及雙向一致檢查；未配對路徑、one-to-many、many-to-one 或固定點碰撞都讓該檔分類失敗。每一個原始差異仍有原 trace key、JSON path、before 與 after。

generated-select-identity-bijection 是現有註記名稱，只證明以上對應；不能只憑名稱斷言差異的產生原因。其因果判讀仍需比對實際操作、source bytes 及同產品控制。

## 原五項控制

| 名稱 | 預期 |
|---|---|
| valid-mapping-with-unrelated-fixed-token | A→B 且 C→C，映射成立 |
| reject-collision-with-fixed-target | A→B 碰到固定 B，拒絕 many-to-one |
| reject-collision-with-fixed-source | A→B 碰到固定 A，拒絕 one-to-many |
| valid-permutation-with-unrelated-fixed-token | A/B 交換且 C→C，映射成立 |
| reject-unpaired-uuid-path | 一側新增 UUID 路徑，拒絕未配對出現 |

這五項是合成的分析控制，不是 App 的工作畫面證據；它們每項原 exact comparator 仍退出 1。舊 v1 固定 B 漏洞的反例原件另留，不將有洞 v1 加入生產守門。

## 報告保留項目

完整 before/after artifact index、ZIP digest、觸發 head 與實際執行 head、原 collector exit、producer hash、各 run exact-comparator.json、identity-review.json、五項控制結果，以及原 T3→L 的 22 個非身分差異附錄均保留。T4 新等待只補上原 timber 操作的 read/catalog 結束訊號；舊差異不重新標成通過。T4 前後全 54 組仍需用同版測具重新採樣與逐 path 判讀。

D53 只用於其指定候選表單原字串保存；I65 的零寫入證據獨立保留。UUID 對應、焦點、捲動、details 展開及 timber 結構差異不能用這兩條當作自動豁免。draftRevision 尚未定義的新語意也不由本診斷決定。

## 最小重驗指令

只需 Python 標準函式庫與 Node；這些命令不啟動瀏覽器或 native bridge。以下 before/after 路徑應指向已核 SHA 的 artifact 展開目錄。每個 --out 都使用新的目錄。

先重播五項合成控制（預設採同目錄原 helper；也可 --helper 指定 artifact 裡的 archived helper）：

```bash
python3 -B tests/diagnostics/inspector_identity_review_controls.py --out /tmp/inspector-identity-controls-new
```

完整前後資料集逐 run 比對：

```bash
python3 -B tests/diagnostics/compare_census_evidence.py /absolute/before/census /absolute/after/census --mode candidate --out /tmp/inspector-census-review-new
```

單一 run 保留 exact 並另外分類：

```bash
python3 -B tests/diagnostics/classify_identity_differences.py /absolute/before/census/face-existingTimber-1400/inspector-characterization.json /absolute/after/census/face-existingTimber-1400/inspector-characterization.json --out /tmp/inspector-one-run-review-new
```

直接執行原比較器，不經註記器：

```bash
node /absolute/after/census/face-existingTimber-1400/inspector_scoped_characterization.source.cjs /absolute/before/census/face-existingTimber-1400/inspector-characterization.json /absolute/after/census/face-existingTimber-1400/inspector-characterization.json
```

此最後命令只要有任何原差異就退出 1。全 census 報告內每個 run 的 exact-comparator.json 是它的原始 stdout；identity-review.json 另列原 exactComparatorExit 與每條差異，沒有修改原輸入或原比較器。完整候選比較的 comparisonComplete 與 exactAllEqual 要分開讀；acceptance:false 永遠不代替人工判讀或原守門結果。

舊 v1 的可選反例重播只在手上確有封存原件時加上 --legacy-classifier；不需要安裝或提交該舊版本。控制的原輸入與每案 exact/identity 原件均留在 --out 中。
