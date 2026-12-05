# #560 中途突變證據與成員原件歸屬

中途提交 [`258a35d2`](https://github.com/ZhiQiYang/geometry-axiom/commit/258a35d2367ae48dd3b465160346996671e76545) 相對唯一父 [`313755fb`](https://github.com/ZhiQiYang/geometry-axiom/commit/313755fb5c323638ab7fa1993e1494860412d4ab) 在突變儲存區新增 300 個檔案，包含 149 份候選、149 份記錄、1 份完整帳本與 1 份原始摘要。沒有修改或刪除既存檔。每個新增檔案的 Git mode、Git blob、長度與 SHA-256 均重算過，300 份完整 bytes 也逐一對回當時的採入 ZIP。[300 條路徑](additions.json) · [歸屬報表](ownership.json)

## 五個成員的邊界

固定 main 為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，受審 #560 為 `9bd2aba2871ec0a6e22973527aa5e05c394b744b`。核對五個成員共 46 個不同提交，包含已進列車的 45 個成員提交、16 個直接接入點，以及 #556 新 head。main 與這 46 份突變樹皆無這 300 路徑；在各自突變樹的其他路徑也找不到這 300 個 blob。中途提交及三個後續公開整合站逐檔保有相同的原始 mode 與 blob。[完整提交關係](graph.json) · [各提交根樹與突變子樹](roots.json)

| 成員 | 進入 #560 的最後成員提交 | 本次核對的現行提交 |
|---|---|---|
| #545 | [`a6a756a4acd1`](https://github.com/ZhiQiYang/geometry-axiom/commit/a6a756a4acd1080452772220d64401f239f8d7d5) | [`a6a756a4acd1`](https://github.com/ZhiQiYang/geometry-axiom/commit/a6a756a4acd1080452772220d64401f239f8d7d5) |
| #552 | [`1c081d80ae1a`](https://github.com/ZhiQiYang/geometry-axiom/commit/1c081d80ae1a448766acf5952c709af2f28ef639) | [`1c081d80ae1a`](https://github.com/ZhiQiYang/geometry-axiom/commit/1c081d80ae1a448766acf5952c709af2f28ef639) |
| #555 | [`e1581aeff463`](https://github.com/ZhiQiYang/geometry-axiom/commit/e1581aeff4632c503eef9f4d8b56799b303aa790) | [`e1581aeff463`](https://github.com/ZhiQiYang/geometry-axiom/commit/e1581aeff4632c503eef9f4d8b56799b303aa790) |
| #556 | [`5bb1c17db314`](https://github.com/ZhiQiYang/geometry-axiom/commit/5bb1c17db3148fe7cb8e7602306db544fc663afc) | [`960b3d6522c7`](https://github.com/ZhiQiYang/geometry-axiom/commit/960b3d6522c771dbd5e4971c254294861d6872ee) |
| #559 | [`f3133d8494d9`](https://github.com/ZhiQiYang/geometry-axiom/commit/f3133d8494d9241532557c803cb3e14b44455c9e) | [`f3133d8494d9`](https://github.com/ZhiQiYang/geometry-axiom/commit/f3133d8494d9241532557c803cb3e14b44455c9e) |

## 兩份原始紀錄為何觸發歧義

中途採入 A 與 #552 各新增 149 個候選。從兩組官方完整帳本及採入 ZIP 逐筆比對，71 對有相同輸入鍵，原判同為 killed 的 66 對、equivalent 的 4 對、crashed 的 1 對。這 71 對只在 execution.head 與連帶的 record_sha256 不同。另 78 對輸入鍵不同。兩份執行、原始檔案及各自的身分均完整保留。[71 對逐筆雜湊](historical-71.json)

在受審的 `9bd2aba2` 上，公開審查逐批呼叫原裁判，觀測 71 個 ID 各有兩份不同且 fresh 的紀錄，另 78 個 ID 無 fresh，3 個退役。原 plan 本身在第一個 M01 歧義中止。此處以 ZIP 核對的欄位相等性和該次執行的 freshness 分別標明。[當時的逐筆裁判回報](https://github.com/ZhiQiYang/geometry-axiom/pull/560#issuecomment-7431166686) · [原文存檔](review-7431166686.json) · [可重算的逐批觀測程式](census.py)

## #556 的來源

最新 [`960b3d6522c7`](https://github.com/ZhiQiYang/geometry-axiom/commit/960b3d6522c771dbd5e4971c254294861d6872ee) 相對列車原先採入的 [`5bb1c17db314`](https://github.com/ZhiQiYang/geometry-axiom/commit/5bb1c17db3148fe7cb8e7602306db544fc663afc) 有 178 個新增檔。其中 158 個是 78 個候選、78 份記錄、1 份帳本與 1 份摘要；另外 20 個檔案來自兩份各 10 檔的架構原件。78 個突變 ID 與上述 71 個歧義 ID 沒有交集。三份 ZIP 均按官方 digest 與長度原樣保存，178 檔逐一核對 Git blob。[三份原件與逐檔對映](556/original-file-map.json) · [成員採入對照](556/approved.json)

## 官方原始 ZIP

| 原件名稱 | 工作 | 原始 ZIP 與 SHA-256 |
|---|---|---|
| mutation-complete-evidence | [46929750930](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46929750930/artifacts/15645455937) | [15645455937](archives/15645455937.zip) · `95c89401b61edaa40b2d9051955c07913ac054de2baf079e93987f11a1119e97` |
| line4-mutation-adopted | [47061712741](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47061712741/artifacts/15697069291) | [15697069291](archives/15697069291.zip) · `4522880d02b7f094407ab0b5924594bc62f900509435addf3ec8cd2070a9520f` |
| mutation-complete-evidence | [46934480808](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46934480808/artifacts/15645289007) | [15645289007](archives/15645289007.zip) · `ff221c82d8dd49122969e48470b9f79a2a1e18871a8da39c87f0e4613e305d74` |
| line4-mutation-adopted | [47061265125](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47061265125/artifacts/15696694124) | [15696694124](archives/15696694124.zip) · `2a6a7687735220901dd756ed1daee05b64e3362dd7f99c586c2012f6e0cc8cab` |
| architecture-repo-evidence | [46934609140](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46934609140/artifacts/15641981377) | [15641981377](archives/15641981377.zip) · `0850f6b3bbe8bab2bbbe5c84dadbcf94dd6f0d356fe872cc218e64166356fd80` |
| architecture-repo-evidence | [46934612751](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46934612751/artifacts/15637240296) | [15637240296](archives/15637240296.zip) · `10b764d7395998fb687ecffed9dac007e5167ffc743942f906f5bef253796b53` |
| mutation-complete-evidence | [46934609140](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46934609140/artifacts/15647298499) | [15647298499](archives/15647298499.zip) · `a4947935e089783f3e8ac001ae7af653ec0130e55c5816f7e3da4580ac8b2404` |

## 中途證據加入前後的原裁判

早期完整產品 `0e7ec367` 有兩份只在突變儲存區不同的樹。五成員完整聯集的原 plan 為 exit 0、strict_exit 1、rerun 78、blocking 0；原 strict check 因 78 份 stale 而 exit 1。含 A 的公開樹，原 plan 與 check 都在 M01 歧義處 exit 1。兩樹的架構守門均 exit 0。[原命令與兩端判決](historical-two-gates.json) · [當次 cloud 原件](https://github.com/ZhiQiYang/geometry-axiom/blob/fdef7924b2ee520194f6d548e1b203ffda0f48e9/complete-product-0e7ec367/original-job.zip)

在 `9bd2aba2` 的獨立審查裡，也曾於暫存樹實際移出 A 的 300 個路徑，原 plan 得到 integrity_ok=true、rerun 78、blocking 0。原完整實跑與新的正式採入另行驗證。[審查者對兩端的逐項紀錄](https://github.com/ZhiQiYang/geometry-axiom/pull/560#issuecomment-7431166686)

## 證據範圍

本頁固定原始歸屬與當時的裁判。後續正式 ME 的 fresh 狀態與完整整合結果由各自的執行原件記載。產品整合的公開紀錄由 [#560](https://github.com/ZhiQiYang/geometry-axiom/pull/560) 接續。[原始五成員與 300 筆對帳](https://github.com/ZhiQiYang/geometry-axiom/blob/61fe0ce74e3cc78fac6ffd5956eabb717eaa998d/reconciliation-264211/index.md) · [完整產品的兩套判決](https://github.com/ZhiQiYang/geometry-axiom/blob/fdef7924b2ee520194f6d548e1b203ffda0f48e9/complete-product-0e7ec367/README.md) · [三個早期來源的完整對照](https://github.com/ZhiQiYang/geometry-axiom/blob/75da863924c926c4a8b2710bfe8321f8cd8b339b/README.md)

## 重算

在乾淨的 Linux 產品簽出樹根目錄執行 `python3 -B /path/to/census.py /outside/product/census.json`。對應受審樹的 71、78、3 來自實際 evaluate 回傳值。程式記錄每個 ID 的候選、完整性與來源後驗證數目，遇到新的輸入結果會保留差異並傳回非零退出碼。

## 最終正式原件

合流候選的完整突變與採入後守門已另行固定。[新正式量測、採入與原裁判的 ZIP](https://github.com/ZhiQiYang/geometry-axiom/blob/b92a51f78964ea3db82df6b689db8f5b71b45080/README.md)
