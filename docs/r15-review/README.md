# R15 唯讀盤點與呈閱資料

本目錄提供公理條文的可重跑盤點與拆段呈閱資料。入口是 `inventory.py`；主稿見 `REVIEW.md`。工具只讀輸入並把 JSON 或 Markdown 寫到標準輸出，沒有覆寫公理、分類表或資料檔的選項。採納前後的產品實作與正式驗收另行處理。

## 三種資料各自代表什麼

| 資料 | 作用與界線 |
| --- | --- |
| `公理層.md` | 正式條文與明示 K／M／W／H 作用域的來源。解析文首四列及明示的 GEO-198 補充分類；未列者保持 `null`，不從歷史候選或用詞推定。 |
| `geometry-core/domain-decoupling/clause-map.json` | 固定歷史候選，只作條號、作用域與文字差異比對。工具不改它的歷史狀態，也不以它覆蓋目前公理。其原核可及後續採納鏈由既有 APPROVAL／adoption 守門另驗。 |
| `analysis-history.md` | 從 PR #331 指定原稿機械抽出的 207 列歷史分析表，保留分類、理由、原稿程式落點與差異欄。原稿 SHA、head、基底均列於檔頭。這四種中文分析分類與正式作用域分欄；舊程式落點仍只是歷史文字索引。 |
| `current-analysis-amendments.json` | 對目前來源提出的 54 列分析更新，包含 33 條文字已變的舊條及 21 條新增。每列固定目前條文 SHA，保留原歷史分析；新分析明列 `proposed-current-analysis`，未當成新公理核可。 |
| `split-proposals.json` | 110 條的 354 個原字句選段，保存全文及每條來源 SHA。選段維持連續順序、無重疊且每字恰一次；桶名不改正式作用域。 |
| `semantic-reasons.json` | 每個混合條文的具體拆分理由、語意風險、跨段約束及原文錨點。全文及逐條 SHA 必須吻合，原文錨點必須確實存在。 |

## 重跑

要重現 #248 的 228 條呈閱稿，從 repository 根目錄用 Bash（含 Git Bash）取出交付時的條文。三份分析附件固定在這版條文。後續 main 採納的新文字另行盤點。

```sh
axiom_witness=$(mktemp)
git show '16f64b652bf9100c8db1d563dbba5b1c7f42a459:公理層.md' > "$axiom_witness"
```

在同一個 shell 執行以下任一命令，產出 JSON 或 Markdown。

```sh
python -B docs/r15-review/inventory.py \
  --axiom "$axiom_witness" \
  --candidate geometry-core/domain-decoupling/clause-map.json \
  --analysis-draft docs/r15-review/analysis-history.md \
  --analysis-amendments docs/r15-review/current-analysis-amendments.json \
  --split-proposals docs/r15-review/split-proposals.json \
  --semantic-reasons docs/r15-review/semantic-reasons.json \
  --format json
```

```sh
python -B docs/r15-review/inventory.py \
  --axiom "$axiom_witness" \
  --candidate geometry-core/domain-decoupling/clause-map.json \
  --analysis-draft docs/r15-review/analysis-history.md \
  --analysis-amendments docs/r15-review/current-analysis-amendments.json \
  --split-proposals docs/r15-review/split-proposals.json \
  --semantic-reasons docs/r15-review/semantic-reasons.json \
  --format markdown
```

重現後可用 `rm -- "$axiom_witness"` 移除該次的暫存檔。

使用者可由 shell 將 stdout 另存為報告；工具本身不建立輸出檔。若已有 Markdown 報告，在相同輸入命令加 `--check-markdown <報告路徑>`，可唯讀核對每個混合條文必有一整行反向引用，且集合必須精確相等。刪掉整行、少一個來源、重複或多出來源均拒絕。

要盤點目前結帳版本的條文及正式作用域，直接讀工作樹的公理。

```sh
python -B docs/r15-review/inventory.py --axiom 公理層.md --format json
```

這個入口會列出目前條號與未分配的作用域。要替新條文製作混合條文呈閱稿，須重新逐條準備分析、選段與語意理由。若把本包歷史附件交給不同版本的公理，三道來源指紋檢查會將 `structural_ok` 設為 `false`，診斷指出需要重作的附件。

固定 Python 套件入口：

```sh
python -B tests/test_b1812_r15_inventory.py
```

正式交付的取證與重判沿原版 intake runner；上述直接入口僅供本地重跑。最初宣告由官方 initializer 產生，計數當時待量測。正式量測通過 30/30，登錄的計數與成本由官方匯入器從該次原始收據產生。[GitHub Actions 原始量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46915537302/job/143582402934)

## 結果與退出碼

- `structural_ok` 表示條文／分類／來源 pin／選段等機械結構通過；重複條號、重複作用域、無效作用域、缺 M 分界、失配 SHA 或選段缺字都會令它為 `false`。
- `needs_review` 表示仍有未確認作用域、歷史差異或未採納提案。未列作用域會保留完整列與完整條文，並逐條列出 `SCOPE_UNASSIGNED`。
- `ok` 只有結構有效且沒有待審項目時才是 `true`。
- exit `0`：`ok=true`；exit `1`：已產出報告，但有結構問題或待審事項；exit `2`：命令列或輸入讀取失敗。不能只憑 exit `1` 推定資料損毀，須一併看前兩欄及具名診斷。

本包固定 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的公理有 228 條。正式作用域已明列 216 條：K 31、M 96、W 32、H 57；其餘 12 條保持未確認。歷史分析為 207 條；加入當下呈閱分析後為 228 條：核心 35、宿主 48、木工 39、混合 106。混合呈閱聯集為 110 條。這份真實輸入的正常報告是 `structural_ok=true`、`needs_review=true`、exit `1`；工具不把未採納提案偽裝成全綠。

## 文字保全與反向引用口徑

只將 CRLF 換為 LF；不修剪原句、縮排或條尾段落分隔。JSON 同時列原始與 LF SHA。每條範圍從正式標頭起，至下一個正式標頭或 `## ` 章節前，尾端空白也保留；D／I／R 的數字條號、粗體標頭及 `D⟨FT1⟩`／`I⟨FT1⟩`／`R⟨FT1⟩` 均納入，跨 family 的正式條號不因所在章節被排除。程式碼圍欄與註解中的範例不被當成標頭。

區段的 `[start,end)` 是條內 LF 文字的 Unicode codepoint 索引，不是 UTF-8 bytes。正式 M 沿明示 K 與 W／H 分界，連標頭前綴都可精確重組。另 14 條沒有這種明示分界，保留正式 H 或未確認狀態，並將未採納選段整理為兩個閱讀區；每段列原段序及原始範圍，組內維持原閱讀順序。

混合附錄採正式 M 與「有效當下分析為混合」的聯集：有新提案時取新提案，否則取歷史分類；歷史欄一直保存。反向引用是目前條文原文中的明寫條號集合，支援中文緊鄰與斜線連寫。範圍只記端點，不展開中間條號；自引不列為反引。這是弱文字索引，不宣稱涵蓋全部語意依賴，也不據此推定產品函式已實作某條。

本工具在 `docs/`，不屬現行架構 manifest 的五個產品來源根。沒有新增產品命令、第二套幾何算法、分類 authority，或改動既有 architecture 衍生報表。
