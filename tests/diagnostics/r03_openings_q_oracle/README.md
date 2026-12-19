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

八個來源撤回在隔離目錄真改產品header。每項before/withdrawn/restored三個子程序必為0/1/0，中間必須真的拋出對應具名 AssertionError，stderr 保留完整 Python traceback；不能印一行 AssertionError 文字冒充；編譯錯、timeout、無關Python錯不算kill。原件與還原bytes相同，命令起迄核產品、裁判、driver及reference的完整指紋。receipt保存命令、exit、耗時、來源和stdout/stderr SHA；相鄰檔為未改原輸出。

## H2 來源銜接

H2 固定總基底 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf` 保留現行 `tests/r03_composition/`，不覆寫成 #503 的舊七檔。逐 byte 比較確認 `api.py` 只增加 `r03-composition/2 → beam_api.evaluate` 的三行分派；Q 的 `/1` 路徑未改。adapter 將此檔綁到唯一實際 SHA-256 `a7d2c0e1f61476089876346bd2185e238e61ee8ab3d376d6c30a1e71bf72665d`，其餘六個 composition pin 及三個歷史 G pin 保留。這是依固定來源重新綁定，沒有 OR pin、動態 HEAD 或略過驗證。

歷史三案 golden 及 seed golden 的 bytes 一律保留。seed 原件為 6292 bytes／SHA-256 `087ceefa076e4a0ad3dc7bb50e26fbd6a41521faf2b805d1b81929fcee6ceb6d`；它內含舊 adapter 與 api 來源摘要。若用 H2 adapter 重生到 checkout 外，須逐值核對全部幾何／材料／政策欄位並另外保留新來源摘要，不能覆寫歷史原件來通過 `--check`。原來源的完整 byte 重現與 H2 新來源的幾何等值是兩項不同驗證。

`test_framing_openings_composition.py` 的 Y108 呼叫 `tests/diagnostics/r03q_h2_fixture_rebind.py::check`，把這兩項驗證放進既有 composition suite。檢查器只在隔離暫存目錄逆向重建上述三行 API 差異與 adapter 的單一 pin／兩行來源註記；逐檔核對歷史 golden 的全部來源摘要後，執行原封不動的 `r03q_seed_fixture.py --repo <核過的歷史原件目錄> --check <本 checkout 的歷史 golden>`。該嚴格 `--check` 仍做完整 byte 比較，golden 與原 generator 均不改。

檢查器接著用目前 checkout 真實來源重新生成，要求所有非 `sources` 欄位完整相等（包含順序），來源欄位集合相等，且差異恰為 adapter／API 兩項；每個新摘要再與實際檔案比對。下列獨立診斷命令會輸出兩種驗證的原始結果及新舊來源摘要；Y108 則讓同一檢查成為正式待驗 suite 的一部分。這項來源銜接檢查不使用 native bridge，不能單獨代表 Q 產品已驗。

```sh
python -B tests/diagnostics/r03q_h2_fixture_rebind.py --repo .
```


native/API 撤回以 `r03_openings_unittest.py` 從真正 unittest 結果擷取 assertion 及 subTest 的 exception message，要求正確測試來源 SHA、正確退出碼、恰跑一個選定方法、零 error／skip／expectedFailure／unexpectedSuccess，且每個 failure 都必須屬於指定標記；不靠 traceback 源碼中出現標記就計成功。Q17 的整條／low-u／high-u 撤回各要求精確標記集合，40 mm 案獨立列出；另測讀取 boundary scratch 的生命期。`r03_openings_unittest_selfcheck.py` 只驗診斷裁判本身，不是 native 或瀏覽器驗收。

本輪正式輸出以 issue #205 H2 普通孔逐片交付為準；尚未執行的檢查均屬未驗。Chromium 正常入口測試 P20550 保留原斷言、時限與 golden，本輪未在 Chromium 實跑。
