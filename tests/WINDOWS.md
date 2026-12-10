# 在 Windows 上跑測試

> 2026-12-04 自 `AGENTS.md` 原文搬出（按需閱讀；只有在沒有 gcc 系編譯器的 Windows 機器上才需要）。

沒有 gcc 系編譯器的機器(本機就是),有兩個地方會**假性**失敗,別誤判成程式有問題:

- `tests/test_modeling_runtime.py` 走 `geometry-core/modeling/base.py`,預設用 `CC`(預設 `cc`)
  以 `-std=c11 … -o` 編 `geometry-core/model_base.c`。MSVC 的 `cl.exe` 不吃這套旗標,
  於是每個案例都先撞 `UNSUPPORTED / BASE_COMPILER`,**比任何其他閘門都早**——
  真正的缺陷會被整個遮住(GEO-153 就是這樣差點被我誤判)。
  **解法**:用 MSVC 自己編一支 adapter,再用 `GEOMETRY_MODEL_BASE` 指過去
  (`base.py` 明文支援這個覆寫)。編到 `%TEMP%\geometry-tests\`,不要編進 repo:

  ```bat
  call "...\VC\Auxiliary\Build\vcvars64.bat"
  cl /nologo /utf-8 /O2 /W3 /U_WIN32 /Fe:%TEMP%\geometry-tests\model-base.exe ^
     /Fo:%TEMP%\geometry-tests\ geometry-core\model_base.c /link /STACK:16777216
  ```

  ```sh
  GEOMETRY_MODEL_BASE="$TEMP/geometry-tests/model-base.exe" python -m unittest tests.test_modeling_runtime
  ```

- `tests/test_modeling_transport.py`(GEO-171 起)吃 `GEOMETRY_TEST_BRIDGE` 直接用預編 bridge,
  不再需要 `cc`;但它會生出 serve.py 與 modeling_cli 子行程,**那些也要 `GEOMETRY_MODEL_BASE`**,
  兩個變數都給才會真的跑(`Ran 2 tests … OK`),只給一個會看到假的 `KeyError: 'derived'` /
  `BASE_COMPILER`。兩個都沒給 → 乾淨 skip。tearDown 在 Windows 改用 `terminate()`
  (`SIGINT` 不支援,原本會漏下 serve.py 行程並讓暫存目錄清不掉)。

  ```sh
  GEOMETRY_TEST_BRIDGE="$TEMP/geometry-tests/bridge.exe" GEOMETRY_MODEL_BASE="$TEMP/geometry-tests/model-base.exe" python -m unittest tests.test_modeling_transport
  ```

- `tests/mutate.py`(GEO-171 起)每個變異編到 `%TEMP%\geometry-tests\mutants\<id>\_mut.exe`
  (不再是 repo 內的 `tests/_mut.exe`——SAC 會擋、平行跑會互撞);暫存 `.c` 寫在 repo 根目錄
  `_mutant_<id>.c`(`#include "geometry-core/…"` 要相對於 `current_geometry.c` 的位置才解析得到),
  被 `.gitignore` 忽略且編完即刪。`MUTATE_RESULTS=<path>` 可把結果寫到別處,
  平行跑幾個 id 時各寫各的、事後合併,別讓多個行程同時寫 `mutants_results.json`。
  變異 exe **依指紋快取**(GEO-225 起:mutant + include 閉包 + 編譯指令相符就沿用,不重編),
  所以只有變異定義或核心來源變了才會產生新二進位;新二進位第一次可能被 SAC 擋,
  腳本會重試 3 次。啟動失敗、逾時、WinError 4551 記 `blocked`(受阻不算 killed,結束碼 2),
  這種受阻仍間隔 12 秒再試。基準線通過後,同一夾具連三次都以存取違規結束
  (Windows `0xC0000005` 或 Linux SIGSEGV `-11`)記 `crashed`:算被偵測到,與 `killed` 分開計,
  不把結束碼變成 2。其他異常結束碼仍是 `blocked`。
  每筆結果帶來源、閉包、變異、**裁判**(`run_tests.py` + 被 `TESTS` 引用的夾具)四組雜湊,
  任一不符就標 `stale`、不計入 killed——改了夾具要重跑 `mutate.py`,不然結果檔會自己說過期。
  `python tests/mutate.py --check` 只讀不跑;`--selftest` 驗它自己的誠實性機制。

`tests/test_bridge_integrity.py` 與 `tests/test_reference_contract.py` 吃
`GEOMETRY_TEST_BRIDGE`;`test_bridge_integrity` 要用 `python tests/test_bridge_integrity.py`
跑(`python -m unittest` 會讓它 `import run_tests` 失敗)。

**編出來的 exe 一律放 `%TEMP%\geometry-tests\`**:Smart App Control 會擋 repo 目錄下
新編的未簽章 exe(WinError 4551)。

### 重編 bridge 的三個坑(GEO-157 各踩一次)

1. **exe 被鎖住時 `cl` 會失敗,但看起來像成功**。`cl` 會先印來源檔名再連結,
   所以「有看到 `web_bridge.c`」**不等於**編成功;真正的失敗長這樣:
   `LINK : fatal error LNK1104: 無法開啟檔案 …bridge.exe`。
   重編前先把 server 與 bridge 殺乾淨:

   ```sh
   powershell -NoProfile -Command "Get-Process bridge -ErrorAction SilentlyContinue | Stop-Process -Force"
   ```

   **重編後一定要驗二進位真的換了**(找該版本獨有的字串),不要只看編譯器的輸出。

2. **剛編好的 bridge,第一次被 python 生成子行程時會被 Smart App Control 擋**,
   症狀是 serve.py 回 `橋接器連線中斷,請重新啟動服務`,而同一支 exe 從 shell 直接跑**沒事**。
   這是 SAC 在評估新二進位。**通常**等十幾秒重試一次就會放行,
   但**不保證**——有時會持續被擋;真的過不去就改走 WSL/GCC 那條路,
   不要去動安全設定。
   重點是:看到這個字串**先當成環境問題**,把「環境阻擋」與「程式失敗」分開記錄。
   GEO-157 時我差點據此誤判 cdp_test 的結果。

3. **截圖預設寫到 `%TEMP%\geometry-tests\`,不會碰 `geometry-web/docs/screens/*.png`**(已提交的截圖)。
   (**2026-10-01 更正**:這條原本寫「`cdp_test.js` 會覆寫 `docs/screens`」。寫下時是真的;
   現在 `cdp_test.js` 與各外掛模組的截圖都只寫 `%TEMP%` 或 `GEOMETRY_*_SCREENSHOT*` 指定的目錄。)
   只有把那些變數指進 repo 才會覆寫;跑完仍看一眼 `git status`,有變動就 `git checkout --` 還原。

### 跑 cdp_test

```sh
GEOMETRY_FEEDBACK_DIR="$TEMP/geometry-tests/fb-cdp" GEOMETRY_BRIDGE="$TEMP\geometry-tests\bridge.exe" python geometry-web/serve.py 8799 &
GEOMETRY_FEEDBACK_DIR="$TEMP/geometry-tests/fb-cdp" GEOMETRY_TEST_URL="http://localhost:8799/" node geometry-web/cdp_test.js
```

兩邊都要給同一個 `GEOMETRY_FEEDBACK_DIR`:P38 會實際送出回報並觸發一次自動擷取,
不設就寫進 repo 的 `feedback/`(混進使用者的真回報)——cdp_test 沒看到這個變數時會略過 P38 的送出段。

真的執行 `app.js` 的 harness 有兩支(headless Chrome 實際點按鈕):`cdp_test.js`,以及
空間/投影/牆高/角材流程專用的 `space_model_test.js`——後者**不包含在 `cdp_test.js` 的完整模式裡**,
要另外跑(同樣要給 `GEOMETRY_TEST_URL` 與 `GEOMETRY_FEEDBACK_DIR`,用法見它的檔頭)。
`canvas_test.js` 與 `tests/*.py` 都只到橋接器為止。動到 `app.js` 的行為就得跑 `cdp_test.js`;
動到空間工作區再加跑 `space_model_test.js`。
`*_test.js` 裡檔名不是這兩支、也不是 `canvas_test.js` / `polydraft_test.js` 的,都是 `cdp_test.js`
用 `require` 載入的外掛模組,不能單獨執行。
