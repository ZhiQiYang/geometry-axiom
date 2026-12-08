# R03 包樑 S2：本輪原始證據

這是本任務在 Linux 雲端的局部研究／既有原生驗證，不是完整包樑產品、正式 CI 或 App 驗收。來源、實際命令、exit code、檔案 SHA-256 及查證界線見 [manifest.json](manifest.json)。沒有提交執行檔或修改正式突變帳本。

## 原件

| 檔案 | 實際結果 |
|---|---|
| [oracle-T-red.log](oracle-T-red.log) | T commit `a887644a3019b09875047b533a67a8578f2856bc`：7 failures、0 errors，均為 `S2_ORACLE_ENTRY` 真 AssertionError |
| [oracle-O-green.log](oracle-O-green.log) | 相同 T 斷言及手算 expected：7/7；oracle bytes 與 O commit `78b67e78c4792a21e4c2d6144e69bbffbb65d8b2` 相同 |
| [withdrawals/receipt.json](withdrawals/receipt.json) | 在 O commit 真實執行五項具名撤回，每項 0/1/0；同目錄存全部15份原始 stdout/stderr 合併輸出 |
| [independent-review/review.md](independent-review/review.md) | 另一位審查員在 O commit 重跑7 tests與48組獨立 probes；附腳本、完整輸入、另外指定 expected、實際輸出及 manifest |
| [bridge-build.log](bridge-build.log)、[bridge.fingerprint.json](bridge.fingerprint.json) | 原建置工具的輸出及來源閉包、編譯參數、執行檔指紋；獨立輸出目錄，沒有覆寫共用 binary |
| [existing-native.log](existing-native.log) | 既有 `/7` 原生15/15、0 skip |
| [existing-oracle.log](existing-oracle.log) | 既有 W7 oracle 10/10 |
| [existing-vertical-native.log](existing-vertical-native.log) | 既有 R43 垂直／負側真足跡及 R41 垂直法向兩項原生測試2/2 |
| [native-scope.log](native-scope.log)、[native-scope.json](native-scope.json) | 五個公開 request 探測，保留完整請求與回覆、取消及前後狀態雜湊；拒絕／取消均零寫入 |
| [registry.log](registry.log) | strict 首錯 `R386_NATIVE_EXACT_EXPECTED: node:framing_openings_session`；allow_pending 的空列表只是宣告形狀合法 |

原生來源基底為 H2 尾 `754d880a890d8628d88628e0e416b58ee1d97998`；本分支沒有改任何產品原生或 App 檔案。原始輸出先於證據打包提交，`captured_at_head` 是收集時 HEAD，不冒充每項執行當下都在最終文件提交。

側封與樑底的完整逐支 oracle、產品 T→P、App、一般畫面可見／可選／尺寸來源、undo／redo、冷開及完整 CI 均未由本證據驗證。整間低面預覽的53支不算包樑。

## 重跑

從 repo 根目錄：

```sh
python -B tests/r03_beam_wrap/test_r03_beam_wrap_geometry_oracle.py -v
python -B tests/diagnostics/r03_beam_wrap_withdrawals.py --out /tmp/r03-beam-wrap-withdrawals-replay
python -B tests/r03_beam_wrap/evidence/independent-review/probes.py .
```

獨立審查腳本的實際參數以 [commands.json](independent-review/commands.json) 為準。該腳本讀 fixture input，但不用原13案的 expected 來產生追加檢查的 expected。

原生部分先用現行官方 `tests/binaries.py` 編譯 fresh bridge，將 `GEOMETRY_TEST_BRIDGE` 指向該執行檔，再跑 manifest 中相同測試及 `tests/diagnostics/r03_beam_wrap_scope.py --out <結果.json>`。本次只變更該建置工具的輸出目錄，沒有變更其編譯方法或來源；完整 build fingerprint 已保留。不要覆用不新鮮的共用執行檔。

正式 suite 目前仍待官方 CI census／成本採入，這些局部重跑不替代 `Native suite measurement`、完整 native shards、ME／AE 或獨立終審。
