# U476 真 native 研究夾具來源

明示來源基底：`bde62952333fb30dbd6c6ba9d38338778b14606a`；本次觀察 HEAD：`99f2cb1333444d7036080f9292be87ac241dc4f2`。基底與下述完整來源 manifest 共同固定本次輸入；不能把基底本身說成已含工作樹修正。

夾具：`r05_takeoff_native.json`；188056 bytes；SHA-256 `f8b3cbec82dbad1283c1716a7fe52809a0322c435ca9353a7750cd7357d9ce93`。

此八例由新編 bridge/model-base、真 space_modeling.preview、每包 verify_package、整筆 replay_stored、input/result 雙端 source-inspect-file、既有普通模型 pack/unpack 產生。沒有手寫模型成功結果；source-inspector.js 的 typed-root 修正與產生器自身都在完整來源 manifest 逐檔驗證。

每次重播由宿主新配隨機 epoch，故 incarnation 和夾具 bytes 可改；模型 pins 來自原 live graph，不取去身分 candidate 的記號。

owner/project/scenario 是明示離線研究條件，不是正式 owner service；僅 literal A/B 普通已放置 D7 正例。新附件與 /2 未接線；既有 /1 的 saved-model/union 仍回 WORLD_KIND。

凍結來源：`tests/fixtures/r05_takeoff_native.sources.json`；1454862 bytes；SHA-256 `cc28dc7d6605ccc08261404daca8e3dba4e0f541204cf6664b0ea5bc58d1364a`。

## 從 repository 根重播

```sh
python geometry-core/timber-takeoff/research/native_reproduce.py --repo . --base bde62952333fb30dbd6c6ba9d38338778b14606a --source-manifest tests/fixtures/r05_takeoff_native.sources.json --out /tmp/u476-native-fresh --candidate geometry-core/timber-takeoff/research/candidate.cjs --fixture tests/fixtures/r05_takeoff_native.json
python geometry-core/timber-takeoff/research/native_root_withdrawal.py --native-artifacts /tmp/u476-native-fresh --out /tmp/u476-raw-root-withdrawal
```

sourceInputs 保留原 binary registry 的 C 閉包與 producer/host JS/Python 保守閉包；完整 sourceManifest 另核所有來源路徑，包括研究目錄、產生器自身、SSOT 與 .gitattributes。baseBlob 固定原 Git 物件，gitBlob 固定實際 Git clean bytes；只有 raw bytes 已等於 base blob 才走快路徑，其餘使用 git hash-object --path。binary／-text 的 CR byte 不能被正規化掩蓋。changes 逐檔列出 before/after gitBlob、bytes 與 SHA-256；不能只核對 fixture 自己的 JSON。

明示 base 物件必須可讀。HEAD 可以前進，但來源 inventory、每個檔案的 bytes/SHA-256、base blob 及完整 changes 必須吻合已凍結 manifest；沒有研究目錄豁免，也不自動接受新來源。來源變更須先逐檔明示 --allow-change 產生一份新的 manifest，再真重跑完整 native 管線；不能改舊 fixture 的 hash 續綠。產生器不接受原地覆寫 manifest。

## 本次相對基底的明示來源變更

- `geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-core/timber-takeoff/research/native_fixture.py.json`：before `{"bytes": 653, "gitBlob": "3658826428587f680cb10fb815e0a93e55f7c002", "mode": "100644", "sha256": "f258822de499a170d09f1e835a00d8a109c2c5413497e4f8ac3803c76fc49f9b"}`；after `{"bytes": 653, "gitBlob": "bd28773b119686c175e894be680af6fba44166ef", "mode": "100644", "sha256": "8963e655a90f1fb7ba3aeea46e5fc6797b3403e525c8f0676554f0ea5e1fa139"}`。
- `geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-core/timber-takeoff/research/native_reproduce.py.json`：before `{"bytes": 657, "gitBlob": "887a9fd2cde27fa8ac8cb2b70a827934dcb2a6c1", "mode": "100644", "sha256": "7632770c0f697526fef8bca168d075ce190acc9473af66760b12426c0856b4d5"}`；after `{"bytes": 657, "gitBlob": "3791dffbb0a7e740b94fe5484ccc689778fc9589", "mode": "100644", "sha256": "b8dcef257659921392ed0f1d80563c36ab1e788a4e87c35950c849c1e250a6d8"}`。
- `geometry-core/timber-takeoff/research/README.md`：before `{"bytes": 6012, "gitBlob": "89c8af5c1e351f026cc35981af8d042c0ede02c3", "mode": "100644", "sha256": "dac57dce9261745b849bb50d9db49b362654226e426183eccb65cc369fb36abb"}`；after `{"bytes": 7574, "gitBlob": "636d29b4317b201d4add26ce78746c1bc980dc11", "mode": "100644", "sha256": "efc4c33e20c90171d3925908699dbd5cf86d85c4514375caf6f18a15ca8137e6"}`。
- `geometry-core/timber-takeoff/research/native_fixture.py`：before `{"bytes": 7899, "gitBlob": "8848ad5da36716a9cfcbde463e36ad8df787690c", "mode": "100644", "sha256": "a696b3741211b9f66d0fbb6ce30900ffd25b2d693a748eb41cb9c3b9a8da0575"}`；after `{"bytes": 11767, "gitBlob": "275a021b50ce6a5cde14f2bd3658e717fc2edb2f", "mode": "100644", "sha256": "ad673f52d115b5e8734f27513423db124e8495162e96ada3618c9fa841fadb64"}`。
- `geometry-core/timber-takeoff/research/native_reproduce.py`：before `{"bytes": 14481, "gitBlob": "4d41cda4c0514c2297c5d673eb3863e524ae8cba", "mode": "100644", "sha256": "b540f4c648197fd9af0de3609a035bf73395f163892c084f0f2b32c86e6ffd05"}`；after `{"bytes": 22056, "gitBlob": "429d8f5d0158f8e9991cf3bdb63e0b5efd5fbb20", "mode": "100644", "sha256": "3ed5b6c9abc18d2a2d077c707d9179c45c28f5a5cbdd771e31ccf609dc5878df"}`。
- `geometry-web/source-inspector.js`：before `{"bytes": 42047, "gitBlob": "e5e34734924da528b676617c4f7f31cdfd4a292c", "mode": "100644", "sha256": "340a1286b08df5a6b216556fa1d5c8dd9028ef8cb1a3c60f9e1ff10468d0d611"}`；after `{"bytes": 42636, "gitBlob": "ad12a43a753b478792bf30585c797fb31e41849f", "mode": "100644", "sha256": "3bca59a8b82c33c0fb72760f24055de238cf43a73bdcb065d0dfcf2a626f3382"}`。

## 保留的歷史原件

- `tests/fixtures/r05_takeoff_native.history/19c00180228f6dfdff65684b47160736d2fae7e9/r05_takeoff_native.json`：185969 bytes；SHA-256 `5f9c5d5bfbd9de1e168acdb7780f8c36e83d2665f023501190f614ee0071dba3`。
- `tests/fixtures/r05_takeoff_native.history/19c00180228f6dfdff65684b47160736d2fae7e9/r05_takeoff_native.provenance.md`：5774 bytes；SHA-256 `35c6b7c3840464b8851483b3ccbfb495f51451c5ff9a79da4e54f1bfe3872831`。

## 本次原始命令與輸出

### build

```text
["/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3", "/workspace/scratch/bfc89f229373/p472-checkout/geometry-core/timber-takeoff/research/native_reproduce.py", "--repo", "/workspace/scratch/bfc89f229373/p472-checkout", "--out", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final", "--base", "bde62952333fb30dbd6c6ba9d38338778b14606a", "--source-manifest", "/workspace/scratch/bfc89f229373/p472-checkout/tests/fixtures/r05_takeoff_native.sources.json", "--stage", "build"]
exit=0; timeout=240 seconds; timedOut=False
{"stage": "build", "ok": true, "binaries": ["bridge", "model-base"]}
```

### native-run

```text
["/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3", "/workspace/scratch/bfc89f229373/p472-checkout/geometry-core/timber-takeoff/research/native_reproduce.py", "--repo", "/workspace/scratch/bfc89f229373/p472-checkout", "--out", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final", "--base", "bde62952333fb30dbd6c6ba9d38338778b14606a", "--source-manifest", "/workspace/scratch/bfc89f229373/p472-checkout/tests/fixtures/r05_takeoff_native.sources.json", "--stage", "native"]
exit=0; timeout=240 seconds; timedOut=False
{"scenario": "single", "producer": "space_modeling.preview", "replay": "equal", "native_readonly": true, "selected": [0]}
{"scenario": "independent-control", "producer": "space_modeling.preview", "replay": "equal", "native_readonly": true, "selected": [0, 4]}
```

### consume

```text
["node", "/workspace/scratch/bfc89f229373/p472-checkout/geometry-core/timber-takeoff/research/native_consume.cjs", "/workspace/scratch/bfc89f229373/p472-checkout", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final"]
exit=0; timeout=90 seconds; timedOut=False
{"ok":true,"live_rows":1,"saved_rows":1,"continuity":"proved","independent_rows":2,"k1_single_new_stock":1,"k1_independent_new_stock":2,"cross_world_saved_status":"UNSUPPORTED","cross_world_union_status":"UNSUPPORTED"}
```

### projection

```text
["/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3", "/workspace/scratch/bfc89f229373/p472-checkout/geometry-core/timber-takeoff/research/native_projection.py", "--native-artifacts", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final", "--out", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final/facts"]
exit=0; timeout=90 seconds; timedOut=False
{"researchOnly": true, "studySchema": "U476-facts/1", "cases": [{"name": "single-unresolved", "representations": 2, "physicalSources": 1, "expectedStatus": "INCOMPLETE", "inputSha256": "66588b5d89d9e74eea30e208431b167ccb6609101d6dda83720d301a0167e969"}, {"name": "single-explicit", "representations": 2, "physicalSources": 1, "expectedStatus": "COMPLETE", "inputSha256": "ba5b5b7c6cf6c60f6bb949662d2ae16ab74348d76bea186d84684b84ea870ec7"}, {"name": "single-exclude-model", "representations": 2, "physicalSources": 1, "expectedStatus": "COMPLETE", "inputSha256": "51336c4624aad19d9732b8824ae6df902be20d6ab45706dd7f2db342e0d68820"}, {"name": "single-revoked", "representations": 2, "physicalSources": 1, "expectedStatus": "INCOMPLETE", "inputSha256": "66588b5d89d9e74eea30e208431b167ccb6609101d6dda83720d301a0167e969"}, {"name": "independent-control-unresolved", "representations": 4, "physicalSources": 2, "expectedStatus": "INCOMPLETE", "inputSha256": "bbcbfa20bfd4f0ec0e909b77bdbb88e1c57e666ba2a97cce18251f27f96c02d3"}, {"name": "independent-control-explicit", "representations": 4, "physicalSources": 2, "expectedStatus": "COMPLETE", "inputSha256": "b177faed1d68bdc206979ed80839ec7b21560f39830f2e9581371a3ed03f6698"}, {"name": "independent-control-exclude-model", "representations": 4, "physicalSources": 2, "expectedStatus": "COMPLETE", "inputSha256": "73d14b38e0d1a7847f7735df11e9e48a8430d9c13723c1fcbbb6f1f22480d60e"}, {"name": "independent-control-revoked", "representations": 4, "physicalSources": 2, "expectedStatus": "INCOMPLETE", "inputSha256": "bbcbfa20bfd4f0ec0e909b77bdbb88e1c57e666ba2a97cce18251f27f96c02d3"}]}
```

### native-root-probe

```text
["/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3", "/workspace/scratch/bfc89f229373/p472-checkout/geometry-core/timber-takeoff/research/native_root_probe.py", "--native-artifacts", "/workspace/scratch/bfc89f229373/p472-checkout/.p472-prep/native-final"]
exit=0; timeout=90 seconds; timedOut=False
{"ok": true, "researchOnly": true, "realBaselineScenarios": 2, "negativeCounterfactuals": 48, "expectedFailure": "typed root guard, not downstream content mismatch"}
```
