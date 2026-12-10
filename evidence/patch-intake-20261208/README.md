# R05／F4b 決策佇列補記：原位置紅／獨立標題綠

本目錄保存第 4 項補丁落檔時實際執行的原始輸出。這是本地文件採納測試的證據；GitHub 自然 CI 的結果須另讀相應 PR head 的 workflow。

## 結果與來源

| 情境 | 原始命令 | 執行項數 | 失敗數 | exit |
| --- | --- | ---: | ---: | ---: |
| 基底未套補丁 | `python3 -B tests/test_domain_decoupling_adoption.py` | 20 | 0 | 0 |
| 原補丁插入原位置 | 同上 | 20 | 7 | 1 |
| 改為獨立標題，置於需求交付落點校正標題正前方 | 同上 | 20 | 0 | 0 |

- 基底：`ee32b146cbf6edfb42d66e97dc5332682bd46597`。
- 修正文件：`fa737e6a6cb9504cd7fa700c44dcf450c0a0eac1` 的 `決策佇列.md`，Git blob `e89fb606ba97aa42ce2d2c7a6dcfd63998905987`。
- 基底文件 Git blob：`312d5dae38ef01174f116e4989c88928c1f210b6`。
- 原補丁來源：[issue #47 留言 7500250216](https://github.com/ZhiQiYang/geometry-axiom/issues/47#issuecomment-7500250216)。`original.patch` 保留當時取出的 3194 bytes，SHA-256 `ce89e054d33254e7c255b3f925a1458b9f98fa3207f51ecc7cea3f67470a55c0`。
- 實跑採用從基底取得的 16 份完整來源／夾具，加上各階段的決策佇列；每份來源先核對 Git blob 與內容雜湊。原測試與逐位元組守門未改。

## 封存內容

`r05-adoption-redgreen.tar.xz`：6892 bytes；SHA-256 `c8911c734d8f6db9744fe93f80275b4822f4d6c752261671eaf01cf003bb06ef`。

封存含三階段各自的 `.stdout`、`.stderr`、`.exit`，原補丁、實際執行留下的 `receipts.json` 與 `source-manifest.json`，以及原始擷取程式 `capture-script.py`。另附 `manifest.json` 與 `SHA256SUMS` 供解包後核對。三份 stdout 均為空，unittest 原始輸出保留於 stderr。

`capture-script.py` 是當時使用的擷取程式原件，保留原始暫存路徑；它所需的完整 `inputs.json` 未重複封存。來源可由上列 commit 與 `source-manifest.json` 的 blob 重建，也可直接依下節用 Git 工作樹重跑。封存中的既有輸出沒有重寫成重跑結果。

## 重新核對

在已取得上述兩個 commit 的 repository 中建立獨立工作樹；以下路徑須事先不存在：

```sh
mkdir /tmp/r05-proof
tar -xJf evidence/patch-intake-20261208/r05-adoption-redgreen.tar.xz -C /tmp/r05-proof
(cd /tmp/r05-proof && sha256sum -c SHA256SUMS)
git worktree add --detach /tmp/r05-replay ee32b146cbf6edfb42d66e97dc5332682bd46597
(cd /tmp/r05-replay && python3 -B tests/test_domain_decoupling_adoption.py)
git -C /tmp/r05-replay apply --check /tmp/r05-proof/original.patch
git -C /tmp/r05-replay apply /tmp/r05-proof/original.patch
(cd /tmp/r05-replay && python3 -B tests/test_domain_decoupling_adoption.py)
git show fa737e6a6cb9504cd7fa700c44dcf450c0a0eac1:決策佇列.md > /tmp/r05-replay/決策佇列.md
(cd /tmp/r05-replay && python3 -B tests/test_domain_decoupling_adoption.py)
```

第二次執行預期 exit 1、20 項中 7 項失敗；請保留原始輸出，勿將它當作執行環境失敗而跳過。第三次預期 20/20。重新執行的耗時可能不同，應另存結果。

## 對既有證據輸入的範圍核對

本次只新增本 README 與封存檔。依 `fa737e6` 的原始規則檢查，且承接的後繼 `ace60081`／`5608791` 均未修改以下規則：

- 架構證據 `.github/scripts/evidence_architecture.py` 的 inputs 取自 manifest 的 sources／exclusions；`tests/architecture_contract.py` 要求兩者均位於完整產品 roots 或明列的 sourceFiles。roots 為 `geometry-core`、`geometry-app`、`geometry-templates`、`geometry-web`、`geometry-guide`；sourceFiles 為 `current_geometry.c`、`tests/__init__.py`、`tests/binaries.py`。本目錄不在其中，亦未改 manifest、scanner、generator 或兩支架構測試。
- Mutation source closure 由 `tests/mutate.py` 自 `current_geometry.c` 與 `geometry-web/web_bridge.c` 遞迴收集引入來源；本次未改這些來源或引入宣告。core oracle 的 `run_tests.py` 與引用 scene 未變。
- `tests/mutation_bridge.py` 的 oracle closure 只取 `tests/*.py`、`tests/*.c`、`tests/fixtures/**/*.scene` 與根目錄 `*.scene`。封存檔與 README 均不符合這些路徑。

上述是本次新增檔案的輸入範圍核對；沒有替代自然 CI 的 freshness gate，也沒有更新架構或 mutation 的結論。文件補記不代表新增 App 入口、L4 或 L5 驗收。
