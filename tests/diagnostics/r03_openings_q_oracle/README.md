# Y1／Q 的 test-only Z2 統一 oracle 對照

`obstacle_oracle.py`、`obstacle_check.py`、`fixtures.py` 是 issue #205 [7173437704](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7173437704) 發布的原件，byte 不變。原archive 441744 bytes，SHA-256 `4e694d3eb226318b8854aae9c197f0d4d38ced5a11ec71f37b711192d6bb8a9f`；已完整核10段與140檔manifest再取這三份。原件仍保留當時 research/pending 標記，不能改寫研究歷史為產品或條文驗收。

Y1 的 `adapter.py` 每次核這三份歷史原件、主線 framing_oracle.py 與 `tests/r03_composition/` 七份 Z2 執行來源的固定 SHA，才由已核 bytes 載入。Z2 來源取自 issue #205 [7239751136](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7239751136) 指定的 T 原件，保持 bytes；測試明設 `seam_retreat=none`、`r_butt=false`，呼叫單一 `api.evaluate` 建構及獨立檢查流程，不繼承 G 的歷史預設政策。獨立 checker 使用 Fraction 的幾何分割、材料及支承計算，不 import constructor 或產品程式。

產品不得 import 本目錄。測試即時生成 expected、由 checker 確認，再以明示且一對一的 oracle ID／native kind 順序映射核對產品每支 kind、role、priority、明選長軸、rect、length、完整原點／軸向及八頂點、板縫與治具記號。產品列不先排序以掩蓋遺漏或重複。新增 `test_framing_openings_composition.py` 對確認後真 references 做板材逐片材料、R43 實際支承、D7／孔邊／RC／主格來源鏈等值核對；from-fill 的原始 `grid.origin=[0,0]` 是協定欄位，不冒充有效起鋪原點，有效原點另由 fill 與 signed lattice 逐值驗證。preview 未提供的研究欄位不冒稱產品已輸出。

```sh
python -B tests/diagnostics/r03_openings_q_oracle/adapter.py --case large_frame --out /tmp/r03q-large-frame.json
python -B tests/diagnostics/r03_openings_q_oracle/adapter.py --browser-golden --out /tmp/r03q-z2-browser-generated.json
```

`fixtures()` 有矩形無孔、light/large/loaded完整G案例及1mm碰主支/短框反例。設備有宣告時G仍只保證幾何，`structural_verified:false`；Q首片缺少正式獨立吊掛能力，產品仍應明確拒絕，不能將G幾何通過等同整體設備合格。

`require_product(case, preview)` 不改時限、不改既有 golden。瀏覽器原件 `tests/fixtures/r03q-openings-golden.json` 保留原始 46354 bytes／SHA-256 `09a38a12c9e7d9d5c5e2044e802e57ec6c6152cdb12247da32d456288f28ac05`；另跑 Z2 generator 的全部 `cases`（輸入及逐支輸出）與它相等。新輸出增加七個 Z2 來源摘要，所以整檔 bytes 與歷史 G 原件不同，不把這兩種來源收據混為同一份。若要留新原件，輸出到 checkout 外並保留 generator 的 bytes／hash，不手填 expected。研究數字不是產品預設，每案必明填全部參數與分類來源。

## P 後的 W 診斷與來源撤回

`w_driver.c`、`w_compare.py`、`w_withdrawals.py` 會編譯新增的產品 W header，只在 P 後執行；T 前的缺 header 編譯失敗不計預期紅。正式 T 紅由現有 native／API 路徑觀察缺少 Q 功能的指定斷言。以下命令都需要明給輸出路徑，避免生成收據到 repository。

```sh
python -B tests/diagnostics/r03_openings_q_oracle/w_compare.py --repo . --scan --out /tmp/r03q-w-scan
python -B tests/diagnostics/r03_openings_q_oracle/w_withdrawals.py --repo . --out /tmp/r03q-w-withdrawals
```

W 比較器有 44 個固定／8 方向基組，`--scan` 再加入 264 個完整 Cartesian 局部 1 mm 掃描，共 308 案。接受及拒絕都與 Z2 的建構器加獨立 checker 比對；設備完整能力明確不支援，不把幾何候選當產品接受。`large_gap340`／`large_gap341` 區分 M−w=340 的連續材料空檔；建構器與 checker 的結論共同決定接受，不略過 checker。另有真 native bridge 掃描，與 W header 掃描分別記錄，不把只跑 W 的結果稱為完整產品驗證。

八個來源撤回在隔離目錄真改產品header。每項before/withdrawn/restored三個子程序必為0/1/0，中間stderr必恰為對應的具名AssertionError；編譯錯、timeout、無關Python錯不算kill。原件與還原bytes相同，命令起迄核產品、裁判、driver及reference的完整指紋。receipt保存命令、exit、耗時、來源和stdout/stderr SHA；相鄰檔為未改原輸出。
