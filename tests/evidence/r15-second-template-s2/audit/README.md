# R15 S2 獨立 P 草稿審計原件

這是唯讀審查員對 P 草稿的局部、獨立檢查。**不是正式 suite 證據、T→P 收據、木工全回歸、架構 freshness、完整 CI 或 R15 終審。** 沒有更改產品／K／W／條文／既有測試。

## 內容與固定來源

- `axiom-audit.md`：條文與九個已在 W/H 的木工接點；本片路徑未發現 pure K 木工政策污染。
- `native.h`、`native.c`：當時審查草稿的唯讀副本。之後若產品改動，這份局部收據不自動涵蓋新 bytes。
- `harness.c`：獨立核對端點與支承幾何、世界座標、BOM 逐件一致性、容量與失敗輸出原子性。
- `capture.py`：以這三份副本重建原執行；K 仍從指定 checkout 原樣連結。
- `compile.stdout.txt`、`compile.stderr.txt`、`run.stdout.txt`、`run.stderr.txt`：實際子行程 raw 輸出。
- `result.json`：固定 main、各份輸入 SHA-256、完整 argv/cwd、環境覆寫、compiler、結束碼。

K 基準 main：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。

重現：

```sh
python3 capture.py /path/to/geometry-axiom-at-fixed-main
```

請先自行核對 `result.json` 的 K 檔案雜湊。腳本不宣稱自動驗了整個 checkout，重跑也不能把不同來源稱為原收據。

## 結果

```text
INDEPENDENT_NATIVE_AUDIT success=288 rejected=672 bounds=2
```

960 組研究配方含正反輪廓、兩種主向、三種有效右手 frame、多種尺寸／偏移／間距／main_every。288 組成功後逐件驗支承端點與世界座標，逐項重算 BOM 件數與總跨度；672 組明確拒絕皆驗 out bytes 不變。另測 D1 大座標和 UINT_MAX main_every、99,999,999 格線需求的容量與原子拒絕。未新增其他測試來美化這份紀錄。

本地初次命令使用全域 `-Wall -Wextra -Werror`，既有 K `grid.c:44` 的 misleading-indentation warning 使編譯拒絕；沒有修改 K，正式捕獲命令保留專案既有的 `-Werror=implicit-function-declaration`。預設 LeakSanitizer 因 ptrace 環境不可用，捕獲命令設定 `ASAN_OPTIONS=detect_leaks=0`；AddressSanitizer 與 UndefinedBehaviorSanitizer 保持開啟。不能宣稱 leak 探測通過。

審查時唯一範圍對齊事項是四筆 perimeter 是否計入協調跨度表。交付方已回覆會在產品契約明寫這是固定研究配方、不是現場固定牆／接頭／強度證明；本資料夾保留的是該說明補入前的當時 header bytes。
