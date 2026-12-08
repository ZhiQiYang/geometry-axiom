# 檢查器 scoped restore：最終特徵證據

此資料集對照 T4 before run **48059627503** 與正式 after run **48066320366**。兩端各有完整 54 組、820 個狀態，使用同版 12 個 producer。before 為基底產品 76dcb05af；after 產品與 P 7f3c12e0 相同，實際 merge head 1118fcd8 的 tree 等於 b38ea1457。

## 結果要分開讀

- 原完整 audit 兩端都保留 collector exit 1：52 組 exit 0、兩個原有 placement focus 失敗 exit 1。
- 原 pane-ID verifier 通過；before freeze 與 after verdict 都以原 verifier 複算，與 CI 產物逐位元組相同。
- 原 exact 比較仍有 10 組 exit 1、44 組 exit 0；720 個狀態逐項相同、100 個狀態留下 584 條原差異。
- 584 條差異全部是 SELECT 身分字串對應，分成 22 個具名欄位群、18 對 UUID 映射，沒有剩餘差異。每條原值、path、label、mapping 及 D53/I65 判讀都保留；沒有刪 UUID、忽略 value 或改寫 exact。
- 原 55 個狀態、153 條純重畫差異整份 JSON 在 T3、T4 before 與正式 after 逐位元組相同。它們仍為焦點 92、文字選取 40、捲動 17、展開 2、checkbox 2。

`acceptance:false` 不變。UUID 雙射是身分對應證據，從相同操作與來源推論為獨立測具專案的實體識別差異；這不會把原 exact 紅改成綠，也不自行決定 draftRevision 語意。

## 實際覆蓋與更正

820 個狀態分成 292 個純呈現、224 個靜態觀察、304 個原 UI 操作 transition。直接按各列 kind 計數，純呈現兩端都是 **132 全欄位重建、40 部分重建、50 僅子樹變動、70 未觀察到重建**。292 份派生覆蓋列除報告來源路徑外完全相同；這項來源路徑比較只用於派生報表，不曾修改原 exact 的比較契約。

先前把整體摘要的 `subtreeOnlyTraces=51` 誤寫成純呈現 51，進而寫成 51/69；51 包含一筆靜態觀察。正確純呈現是 50/70，原始摘要與原件仍保留。純呈現共有 6,262 次欄位替換觀察，這不是不同欄位的數量；兩端 no-write、同窗格重複 ID、renderer error 均為 0。

## 必須保留的一項靜態觀察差異

`auxiliary-rule-cases-1400 / rule-cases-retained` 的 `#assemblyWorkspace` 沒有呼叫 renderer；原 helper 只在 modal 狀態觀察兩個 rAF。before 沒觀察到 child-list 變動，after 在 `#asmCasePanel` 觀察到一筆新增 2、移除 1 的變動。

原 inventory 的 status 相同；原 PNG 也逐位元組相同，但 PNG 在 capture 前取得，只證那個截圖時點。原 inventory 沒有 bodyText。0 個欄位或相同 PNG 都不能證明整個觀察窗內所有文字與 DOM 相同。

未改的 RuleCaseHost 路徑為 retain commit → retire → queueMicrotask open → 非同步 binding 讀取／建立 → replaceChildren(notice,mount)，與觀察到的旗標差異相容。這是來源支持的非同步重開時序推論，不是完整逐事件時序證明；未找到此次 scope 重構新增可見回歸的證據。原 helper 的 comparable 定義從凍結版即未含 mutations/派生 coverage 旗標，沒有後加忽略規則。完整具名記錄與來源行號見 static-observation-review.json。

## 檔案索引

| 檔案 | 內容 |
|---|---|
| summary.json | 原退出碼、完整度、原 exact 紅、身份分類與覆蓋界線 |
| source-proof.json | 兩端 165 JS／12 producer、54 服務、Git tree、原 verifier 與 artifact digest |
| difference-review.json | T4-D0001～T4-D0584：完整逐 path 原值與 D53/I65 判讀 |
| identity-field-groups.json | 22 個欄位群及每條 differenceId 的完整分割 |
| identity-mapping-index.json | 18 對映射、固定點約束及全 UUID 集合證據索引 |
| baseline-redraw-differences.json | 不修改的 153 條既有純重畫差異原件 |
| original-153-preservation.json | before/after 原件 byte equality 與 SHA |
| static-observation-review.json | 唯一觀察旗標差異的獨立來源審查與限制 |
| independent-exact-identity-review.json | 獨立重算全部 54 exact、584 葉及全檔 UUID 前向／逆向證據 |
| independent-difference-review.json | 584 具名列與原 exact 一一對應、22 群全量分割、條文界線複核 |
| pure-coverage-independent-recheck.json | root 對純呈現 292 列及 132/40/50/70 的獨立重算 |

## 重現

原 ZIP 的 run、artifact ID、bytes 與 SHA 在 summary/source proof 中。先核對兩包原 ZIP，展開時保留其 `census/` 目錄。以下命令產生新分析目錄；不修改原輸入或 gate，也不啟動 Browser：

```bash
python3 -B tests/diagnostics/compare_census_evidence.py /absolute/before/census /absolute/after/census --mode candidate --out /tmp/inspector-review-new
python3 -B tests/diagnostics/inspector_identity_review_controls.py --out /tmp/inspector-identity-controls-new
```

完整分析包另外保留每個 run 的 exact-comparator.json 與 identity-review.json、兩端原 verifier 複算原件、五項控制的原資料，以及 static 兩端完整 trace/inventory/PNG。分析程式正常退出 0 只表示產生報告；原 exact 退出碼仍列於各 run 原件。raw API／下載 transport 原件不放入本公開資料夾。

D53 以 `公理層.md:1057` 的候選列原字串保存要求解讀；I65 以 `:1977–1978` 的寫入時機及相同值不新增復原步驟解讀，不擴張成焦點／捲動／整窗 DOM 豁免。draftRevision 的既有相依與限制見上層 inspector-scoped-restore.md，這份觀察不作新的設計決定。舊 22 條 timber loading 採樣差異另保留歷史附錄，未追溯改成通過。
