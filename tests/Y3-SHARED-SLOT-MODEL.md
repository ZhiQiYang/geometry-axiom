# Y3：共用原生候選槽的多功能、有界可執行模型

基準為 main `f9c911cb17028e1fac633f15a0823f839de00ede` 加原 Z3 第一片 T／P。
行為規範仍以 `公理層.md` 的 I8／I8a／I55、D60／D61 為準；本文件沒有修改條文。
`tests/z3_transaction_model.py` 的新模型檢查單一 native 候選槽的仲裁、精確取消及代表性確認，
不是產品模擬器，也不是瀏覽器、bridge 或原生產品已通過驗收的證據。

## 1. 舊模型保留，新模型另列

原九個單功能／peer profile、原十五項校準及不變量保留。
`r03-main-peer`、`r03-proposed-peer` 仍代表原第一片 P 的固定來源；它們繼續產出既知搶槽反例。
不能因本片修了 native 仲裁，就把這兩個歷史 profile 改綠，或把它們誤寫成目前本片 P 尚未修正的產品結果。

新增 `y3-native-shared-baseline` 與 `y3-native-shared-proposed`。
每個命令是一個完成的原生命令轉移，沒有將同一命令的送出、執行、回覆拆成三步；
因此新模型的兩步 R03 反例與舊 peer 模型的三步見證不是不同產品結果。
失答、未知結果、重啟及前端退休清理仍由原 profiles 及獨立產品測試承接。

| family | 固定來源 | 原生候選與識別 | 本模型的 caller 數 |
|---|---|---|---:|
| `r03` | `geometry-web/framing_template_bridge.inc:298–348` | 排他候選；token＋ownerKey | 2 |
| `engineering` | `geometry-web/engineering_bridge.inc:190–256` | batch kind 0 的軟候選；精確 token | 2 |
| `r02-panel` | `geometry-web/panel_fill_bridge.inc:251–261` | batch kind 3 的軟候選；精確 token | 2 |
| `pf6` | `geometry-web/panel_fill_builder_bridge.inc:47–53,315–420,438–476` | suggestion 是獨立 proposal；select 後的候選共用 native 槽，精確 token | 2 |

這四個 family 共用 `geometry-core/transactions.inc:526–549` 的 `g_preview`，
沒有各造一個槽，也沒有把 R02 與 PF6 合併成同一 family。
`scene-load` 的 `g_load` 不屬於這個槽，未混入本模型。
R11、R17 也有產品端排他候選，但本模型沒有假稱已探索這兩個額外 family；其 native 接線由產品 T 另驗。

**family 不等於 owner。** `family/client/token/key` 保留在完整狀態裡，兩個 caller 不做對稱合併。
caller 用來追蹤誰持有回覆與宿主租約，不捏造原生程式不存在的登入／連線身分授權。
原生取消憑 family 與 token 配對，R03 另需 ownerKey；本模型不允許 caller 憑空取得別人的完整 token。
若實際把同一完整 capability 交給另一個 caller，不能假稱 native 還會因其 client ID 不同而拒絕。

## 2. 明確的仲裁政策

| 目前 native 槽 | incoming 命令 | 基準模型 | 修正政策模型 |
|---|---|---|---|
| R03／PF6 selected 排他候選 | engineering 或 R02 preview | 原 `batch_preview` 會取代 | 拒絕；原候選、識別、租約義務與正式資料原樣保留 |
| R03 排他候選 | R03 preview、PF6 select | 原路徑已拒絕 | 保留原拒絕 |
| R03 排他候選 | PF6 suggest | 原來可以建立 proposal，不改 R03 槽 | 拒絕；不在排他候選存活時啟動另一 proposal |
| PF6 selected 排他候選 | PF6 suggest／select，包括同 family、同 caller | 原 `pf6_pending_clear` 可清掉或取代舊候選 | 一律拒絕；必須先完成舊 token 的精確取消 |
| engineering／R02 軟候選 | engineering 或 R02 preview，包括跨 caller／跨這兩個 family | 合法軟候選替換 | 保留 |
| engineering／R02 軟候選 | R03 preview 或 PF6 select | 拒絕既有 pending | 保留 |
| engineering／R02 軟候選 | PF6 suggest | 只建立 proposal，不清共享槽 | 保留 |
| 空槽 | 合法、有當前來源的 preview／select | 建立候選 | 保留 |

PF6 的同 family 不構成替換許可。兩個 client 可持不同 suggestion generation；
另一個 client 的 suggest 原先會清掉第一個 client 已選定的候選，卻沒有結清第一個宿主仍持有的租約。
同一 client 再 select 也不能以「同 family」代替精確取消。
正常 App 先 `cancelToken`、再 suggest／select 的順序仍可達。

軟候選沒有被強加永久排他租約。它被合法替換後，舊 token 的取消與確認保持不生效；
目前仍在 native 槽內的軟候選則仍須能被目前精確 owner 取消。

## 3. 取消可達性有獨立裁判

`exclusive_claims` 是已接受排他 preview 所產生的持續義務，只有該 owner 的精確取消或確認可以終結。
它不是由「目前槽還是不是我」重新計算；否則搶槽後把舊 owner 從 live 集合刪掉，模型會錯誤自洽。

`shared_cancel_unreachable` 對每個持續排他義務及目前槽的精確 owner，真的呼叫其取消轉移。
必須在一個原生命令內釋放該候選及其義務，保留其他義務與所有正式資料，才算有可達清理路徑。
這裡假設 native 命令可正常執行並回覆；不是永久斷網時的無條件活性保證，也不是按鈕現在必須可按。

另外的保全不變量直接檢查 incoming 命令有沒有改掉既有排他 owner、錯誤取消有沒有清別人的槽，
不依取消可達性一項自我背書。
具名負向校準把取消轉移改成原地不動，讓模型表面上仍保持完美 owner 一致性，
獨立裁判仍須指出 `Y3_LIVE_EXACT_OWNER_CANCEL_REACHABLE:<family>`。
另有直接構造錯誤端點的校準，檢查搶槽、遺失義務、錯 owner 清槽、取消偷寫、確認少歷史及配號錯誤。

這些都是模型裁判校準，不能代替對 native guard 做具名撤回或實際重播。

## 4. 「所有最短反例」的精確定義

對**每個具名斷言**，報告所有長度最短、事件序列不同的首次失敗路徑；
它的所有真前綴都必須滿足全部不變量。不同斷言可引用同一事件序列。
owner 保全及取消可達性分別以被影響 family 命名，避免較短的 R03 缺陷掩蓋 PF6 的獨立最短反例。
這不是列出任意違規之後的所有次生錯誤，也不是把所有長度不超過 bound 的失敗路徑全部列出。

BFS 的規則為：

1. 完整不可變狀態是去重鍵，沒有只保留 phase、family 或目前 slot；包含每個 caller 的目前及舊 handle、持續義務、proposal generation、所有抽象歷史及配號欄位。
2. 每個安全狀態只在最短距離展開一次，但保留**所有等距 predecessor edge**。兩條同長前綴匯合到同一狀態，兩條都保留。
3. 所有已啟用 edge 先交裁判，再做狀態去重；自迴圈及到已見狀態的 edge 也檢查。
4. 違規 edge 的端點不再展開。若同一端點另由安全路徑抵達，仍可作為安全狀態展開，不讓先前的違規訪問污染安全去重。
5. 持續探索整個 bound，不在找到某斷言第一條反例時停下。探索完成後才由 predecessor DAG 展開每個斷言全部最短序列。
6. 反例去重鍵是「斷言＋完整事件序列」。state、time 或反例數上限任何一項超出都失敗；反例枚舉與最後一個裁判呼叫也受時間守門。

這對有限、確定性的 step／judge 及唯一事件名稱表成立。狀態完全相同後，更長的安全前綴不可能產生更短的首次失敗。
原地拒絕仍是已檢查的 edge；較長且只多出拒絕的事件序列不會冒充最短反例。

CLI 成功 exit 0 只代表完整報告產出，**不代表無反例**。
超限 exit 2；有 `--output` 時會以 `completed:false`、空 `profiles` 及明確 error 取代舊輸出，
避免失敗重跑留下前一份綠色 JSON。部分掃描不能產出 `completed:true`。

## 5. 本次可完成的探索界線與結果

先試 depth 8、沒有額外成功 preview／suggestion 次數限制，200,000 狀態上限不足，程式 fail-closed。
正式可完成報告明列：

- depth = 8 個原生命令。
- 四個 family，每個兩個 caller；單一 native 槽。
- 成功 staging 最多 3 次、PF6 suggestion generation 最多 2 次；token 不回收、不重用。
- 代表性正式值為 0／1，history bound = 2；沒有截掉舊歷史。
- state limit = 200,000、每 profile 30 秒、反例數上限 = 200,000。
- 到 staging／suggestion／history 界線後只停用需要再成功配置／提交的事件；會被排他 owner 拒絕的請求仍保持可執行。

每份 JSON 同時列出 `bounds`、`disabledAtBounds`、每個事件的啟用與停用計數。
這些是搜索域，沒有改產品容量或正式 timeout，不能解讀為產品只有三個 token 或兩代 suggestion。

```text
python -B tests/z3_transaction_model.py --depth 8 --history-bound 2 \
  --shared-preview-bound 3 --shared-suggestion-bound 2 \
  --state-limit 200000 --seconds 30 --counterexample-limit 200000 \
  --output <all-profiles-depth8.json>

python -B -m unittest -v tests.test_z3_transaction_model tests.test_y3_shared_slot_model
```

| 新 profile | 狀態 | 已啟用 edge | 完整最短反例 |
|---|---:|---:|---|
| baseline | 24,931 | 227,110 | 44 筆斷言紀錄；22 條不同事件序列 |
| proposed | 22,401 | 248,332 | 0 |

基準 R03 有 8 條不同最短序列，長度均為 2：兩個 R03 caller，各遇到 engineering／panel 的兩個 caller。
每條同時違反 owner 保全與取消可達性，共 16 筆斷言紀錄。

基準 PF6 有 14 條不同最短序列，長度均為 3：先由兩個 caller 之一 suggest＋select，
再遇到四個 soft preview、兩個 caller 的 suggest、或同一 caller 的再 select，共各 7 條。
每條同時違反 owner 保全與取消可達性，共 28 筆斷言紀錄。
原始 JSON 保留每條完整事件序列及最後一步前後狀態，沒有只留每斷言第一條。

四條具名可達性見證也逐步附在 proposed JSON：

| 具名見證 | 長度 | 檢查內容 |
|---|---:|---|
| `Y3_THREE_FAMILIES_EACH_ACQUIRE_AND_CANCEL` | 6 | R03、engineering、panel 各自取得並精確取消 |
| `Y3_THREE_FAMILIES_WITH_PF6_EACH_ACQUIRE_AND_CANCEL` | 7 | R03、PF6、panel 各自取得並精確取消 |
| `Y3_FOUR_FAMILY_CONTENTION_RETAINS_EXACT_OWNER` | 5 | R03 已持有時，engineering、panel、PF6 依序競爭，原 owner 仍可取消 |
| `Y3_SOFT_REPLACEMENT_THEN_PF6_OTHER_CALLER_CONTENTION` | 7 | 合法軟候選替換後，PF6 持有時擋住另一 PF6 caller，原 caller 可取消 |

這些直接執行模型的可達性見證補充 BFS 的狀態圖，不宣稱 BFS 儲存了所有含原地拒絕的較長路徑。

## 6. 校準及未驗範圍

舊十五項校準保留，新二十項具名校準包括：等長 diamond、平行終端 edge、安全訪問不被違規端點污染、
找到反例仍探索至界線、反例數上限、最後一個裁判逾時、輸出枚舉逾時、重複 alphabet 拒絕、
CLI 失敗覆寫舊成功檔、全部 44 筆原始反例的精確集合、修正完整搜索及四條多 family 見證、
雙 caller 排他矩陣、PF6 同 family 競爭與先取消順序、軟候選語意、錯誤識別取消、獨立活性及注入端點、一次確認。
原 R03 最短反例校準由一條 preflight 拒絕擴充為同時要求 preflight／TOKEN 的兩條同長序列，沒有移除原斷言。

未證明：任意深度、更多 caller、任意 token／proposal 數、所有 native family、所有幾何／payload、
所有 normal UI 路徑、完整傳輸失答組合、native 與模型逐步 refinement、位元組相等及永久斷線活性。
正式產品的 red／green、錯 owner 不取消、原 exact owner 可取消、same-family PF6 與 R11／R17 入口，
必須另見產品 T 的真 native／bridge 輸出及撤回證據；不能拿本模型綠燈取代。
