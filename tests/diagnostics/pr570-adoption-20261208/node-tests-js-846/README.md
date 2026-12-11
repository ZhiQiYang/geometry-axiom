# PR #570：node:tests-js 的 846 項正式量測原件

官方量測已通過：**846 項實跑、846 項通過、0 失敗、0 略過、0 取消、0 todo**。
原 child exit code 為 `0`，`source_stable=true`，沒有環境問題或 crash。

## 來源

| 項目 | 官方值 |
|---|---|
| source commit | `e4dd68e22d9d303b707329b5c7ba2d0a2fde891d` |
| workflow run / attempt | [`48092990568`](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48092990568) / `1` |
| job | [`147571406739`](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48092990568/job/147571406739) |
| artifact | `native-suite-measurement` / `16181034583` |
| 套件 | `node:tests-js`（48 份原測試檔） |
| Node | `v24.22.3` |
| 套件實測秒數 | `174.59236645698547` |
| 報告整體秒數 | `214.47223183700004` |
| 原報告 acceptance | `false` |

這份交付只保留 B09 的正式原件與來源核對。**沒有把本次量測採成新的 historical 成本，
沒有修改任何套件計數、成本、排程上限或守門。** `acceptance=false` 原樣保留；
這份量測不替代 #570 最後 head 的自然 CI，也不代表瀏覽器 diagnostics 已經通過。

## 原件與核對

`originals.tar.xz` 內保留 GitHub 原 artifact ZIP、從該 ZIP 逐 byte 取出的 `report.json`
與 `logs/node_tests-js.log`、完整原 job log，以及 run、attempt、job、artifact、commit
的官方 API JSON。`job-object.json` 與 `artifact-object.json` 直接取自官方 collection
內對應物件的原始 JSON 範圍，沒有自行補寫來源值。每份檔案的 bytes 與 SHA256 見
包內 `manifest.json`。

另附本機來源核對 `current-binding-verification.json`：在候選
`d653c2fbe89fa079c403981ad89d802eccebee1c` 使用未改的原 `native_registry.load_registry` 與
`measurement_binding`，讀到 383 套件，`node:tests-js` 的宣告鍵及 48 份來源
bytes／SHA256／LF SHA256 與 e4dd 官方量測逐項完全一致。瀏覽器與 P4921 成本檔
不在這 48 份來源內。歷史成本檔在 e4dd 與 d653 的 Git blob 同為
`2d1c92f729b52b87ba37dbefc81471008b0c6958`，仍是 `historical-timings`、來源
`d6daa376fbcef3d0248b76f1c37486b1aefd7bb718422bbff235d9ced39c9052`。

原 artifact ZIP 為 `34752` bytes；SHA256
`3a55b3174fe07d1351a2201d892934ab3c5b0e0969401f35bdab8f3192d6c4a6`，與 GitHub artifact 的官方 digest、size 完全一致。
報告 source、run、attempt、suite 都與官方 metadata 一致；原 child log 的六個總計
欄位與報告相符，846 是這份原件的實跑結果。

外層原件包為 `76780` bytes；SHA256 `66e04cd1a2052aa864124143564e9f596c67df4ba6a4d8504bbf5131d8f60f50`。
外層是保存原件的封裝，內層 `artifact.zip` 保持下載 bytes，沒有重打包冒充官方 ZIP。
