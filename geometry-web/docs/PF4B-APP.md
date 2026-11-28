# PF-4B App：從正式鋪排明取獨立網格

本片承接 issue #507 工作包 W3，設計及實作原件交付在 issue #128。這是本地可重現的實作候選；未推送、未建立採入 PR、未合流，也未把使用者核收標為完成。公理層.md 不修改。既有 R02 各片的 L0–L5 不因本片局部測試改變。

## 固定相依與採入順序

| 相依 | 完整版本 |
|---|---|
| main | `f9c911cb17028e1fac633f15a0823f839de00ede` |
| PF-6 App #469 | `2b5a8d187265ad1e561e4cf4fffd2fbc6cb8e79d` |
| PF-4B native #474 | `4e7ed4470706c539ef389fa7cff9357b7b25a671` |
| Y3 累積 T／P | [issue #382 原件索引](https://github.com/ZhiQiYang/geometry-axiom/issues/382#issuecomment-7242187453) |
| 本地相依基底 commit | `90210aee601debbcf46f4862d0f4d5264f99a582` |
| 本地相依基底 tree | `3f7f28c931064f48d168be1b857d3853dbcdc403` |

採入順序是固定 main → #469 的來源差異 → #474 的來源差異 → Y3 累積 T／P → W3 T → W3 P。Y3 已包含 Z3 S1，不重複套舊 S1。相依 PR 另附的歷史 evidence 不作為本片的驗收原件。基底唯一來源衝突在 `reference-workspace.js` 的 `beginTimberConfirmation`：同時保留 PF-6 的 owner stamp，以及 R03 非消耗拒絕後的精確取消權。交付包附可重建的基底差異及雜湊；上述本地 commit 不是遠端 PR 身分。

#474 預審點名的新 suite 正式登記、需求帳進度與 guard 敘述問題，仍需依原件核收；本片不將局部綠燈轉成它們的正式通過。#469 既有 P1284 的能力／入口契約衝突，以及合成來源上的 P2052 成本來源校驗也須另列，不能改舊 golden 或手填計數來放行。

## 一般 App 路徑與入口減項

面內屬性 → 面設定 → 完成面與鋪排 → 正式鋪排結果 → 展開「鋪排 #N 動作」→「取獨立網格快照」。

原本每份結果常駐的「建議角材」按鈕收進同一個「鋪排 #N 動作」展開區，與快照共用入口；沒有新增頂層工具列按鈕或全域工作區。快照表單在原 inspector 取代原完成面表單、說明與操作列。返回時重讀正式來源、重新選到原 fill，並展開同一動作區，使兩個入口仍可由鍵盤抵達。

使用者明設名稱，並明選主支方向「無／U／V」；方向初始不代選。預覽只顯示原生候選內的新格名稱、識別及兩軸 panel、gap、anchor、stagger，不在 JavaScript 重算格線、錯縫相位或裁片。預覽期間停用輸入，取消後可以重開修改；確認按鈕只依同份完整原生候選與目前 owner 放行。

成功後保留本次原生確認的普通 D29 識別，提供「開啟此網格的既有編輯器」，沿原 `GridSystemEditor`／`InfiniteGridWorkspace` 修改、保存、復原與重做。快照表單及成功結果都明示：之後改鋪排不更新快照，改快照也不更新鋪排。

## 資料與原生邊界

依現行 D29／R44，新物件是普通 D29 值定義，沒有另一種快照儲存格式；沒有 fill、材料或尺寸參數卡活引用，不暗建 D30 配置、D10 主格、宿主或細分規則。名稱不作永久身分或來源綁定。新 ID 取自原生 `newid.gridSystem`；前端不以最大值加一配號。

原生能力另以 `engineering-read.state.panel_fill_snapshot` 回報：

```json
{"schema":"panel-fill-snapshot-native/1","supported":true,"complete":false}
```

舊 PF contract 的 `supportedActions`、`capabilities`／`native_capabilities` 精確清單不因此偷升版本。只有正式來源、沒有尚待確認的編輯、且服務宣告上述 profile 時，快照入口才可使用。

| 入口 | 責任 |
|---|---|
| `POST /panel-fill/snapshot/preview` | 閉合欄位 `schema`、uint64 文字 `expectedRevision`、`input`；input 僅含 fillId、gridId、name、mainAlong。帶原 session、requestId、ACK 並共用 recorded API。 |
| `panel_fill_snapshot_transport.py` | 映射單一 native `export-fill-grid-snapshot` 操作；拒絕附帶 operations、未知鍵、重複鍵及不合法型別，不計算幾何。 |
| `engineering-confirm <token>` | 原 native 候選提交；App 只在 token 與 PF-4B owner 同時吻合時走共用確認 observer。 |
| `engineering-cancel <token>` | 精確清理原候選，包含失效或退役後保留的清理權；不冒用普通 `cancel-preview`。 |

前端核對 native before／after 的來源與本次讀取完全相同，幾何只多一份完整 D29；兩軸須是精確安全整數的直接值且 `anchorExplicit:true`，禁止活引用與暗藏套用。候選 `none` 主支方向的原生 D29 表示是 `null`，不擅改 native schema。

本片只承接 #474 原生接受的規則型鋪排。**完整 R44 局部 seamOverrides／任意有效板縫的表示仍未提供。** 未知欄位拒絕只按現有 parser 實際範圍描述；不把 canonical 根層 guard 擴張成所有未來巢狀欄位保證。原生拒絕照實顯示，不由 JS 補成近似快照。

## 候選、租約與回執

沿 [Z3 狀態機](https://github.com/ZhiQiYang/geometry-axiom/issues/382#issuecomment-7239620263) 與 Y3，快照和 PF-6／R03 共用 host lease、確認 gate、原回執及單一歷史 observer。原生也會根據實際解析的 export operation 將該 engineering batch 標為 `panel_fill_snapshot_batch`，納入單一候選仲裁；一般不含 export 的 engineering batch 保持原軟候選語意。假指令標籤不能取得 owner，晚到預覽不能覆寫它。

| 狀態 | 允許動作／必保責任 |
|---|---|
| 尚未預覽 | 編輯名稱與明選方向；可直接返回。 |
| 預覽在途 | 保留原 requestId；來源退出時等晚到結果精確清理。 |
| 完整可確認候選 | 確認或精確取消；連點不能重複提交。 |
| 原生拒絕或來源失效 | 撤銷確認權，保留原 token 的取消；不能因清掉畫面資料而丟掉 lease。 |
| 確認未送出 | 不建立未知回執；仍可核對來源後確認或取消。 |
| 已送出但結果未知 | 禁止重送；只查原 session／requestId。成功回覆缺令牌也屬未確認，不釋放成假取消。 |
| 退役後 | 保留原回執與清理權，復連的 loading 階段可走精確取消白名單；只有清理成功或權責已確定終止才移除。 |
| 已確認 | 釋放候選；一次 undo／redo 對應同一筆正式變更。 |

`batch_confirm` 對預覽本來就不合法的 `!valid` 回 `TOKEN`，候選仍在；只有後續 `STALE`／`INVALID` 消耗分支才已丟棄。原 #474 測試 helper 原先利用一般軟候選自動覆寫無效候選；T 只在全部原 assert 後新增精確 `engineering-cancel` 及零寫入 assert，以反映 W3 新增的獨占契約，原斷言全部保留。

跨 native session 不重播同號 token；缺少耐久舊回執時維持結果未確認，沒有宣稱跨程序結果可憑空查回。已知舊候選與未知確認的處理分開，舊頁不能取得新工作階段的確認權。

## 測試與正式核收

T 包含新的 native owner suite、前端 session／host／workspace／HTTP 契約、P5073 strict Canvas module，以及獨立 .gcanvas 冷開診斷。測試先在固定基底跑具名語意紅，再套 P；各層具名撤回 0／1／0 的命令、退出碼、失敗理由、來源與 binary 雜湊放交付索引。缺依賴、來源 stale、啟動失敗及 timeout 不列作撤回成功。

P5073 以真 Chromium 在 1400×900 及 390×844 走一般面內入口，檢查明選、原生預覽逐值、取消後 world／revision／identity／newid／附件／history 不變、確認只一筆、undo／redo 及雙向修改。冷開診斷使用實際另存下載的完整 .gcanvas，在新服務及新 browser profile 開啟，檢查場景／fill／D29 一致、未重跑 snapshot，再由一般 UI 修改兩側證明獨立。測試 fixture 建立使用明列 native 命令；被驗的快照入口與後續操作使用真指標／鍵盤。這不等於全程只用 UI 建立所有前置資料的 L4 使用者核收。

確認前後只將 `cx`／`cy`／`hasPos` 三個 D12／I14 展示欄位獨立核對，其餘 D29 row 全欄必須逐值相同。既有 `renderObjects` 會替普通新卡寫畫布位置；真原生實驗已驗這不改 definition hash／revision、identity、grid-query 或 undo 筆數，但會改保存用宿主 project revision。測試等讀回及排卡完成後才固定正式 dump，避免把尚在途的展示寫入誤當成開啟編輯器造成的變更。

依 D59 身分帳 v1 的既定範圍，普通網格不新增永久身分 mark；本片確認應保持啟用中的 ledger 完全相同，並只讓原生 `newid.gridSystem` 前進。測試不擴充身分帳範圍，不把配號器與永久身分 mark 混為一項。

新套件用原 `tests/native_registry.py --init-suite`；新 Canvas 用原 `canvas_registry.js stage-module`；新架構來源／排除用原 `architecture_contract.fragment_manifest_files`。未手填 census、成本、舊 golden、mutation 帳本或架構衍生收據。

新增 snapshot POST 使既有 iframe router 的精確來源 pin 失效，這項不是前置 PR 的舊阻擋。已逐段重審 `serve.py`：移除新增的一個 1 MiB admission 項與一個 POST 分支後，整份 AST 與相依基底完全相同；GET、scenario 選取、根頁路由與 iframe driver 保持原文。`tests/diagnostics/pf4b_app_stage.py` 固定已審 before／after／driver SHA，以原 encoder 只更新該一份作者 route 片段，拒絕其他片段變動。原 scanner 已在補齊所有既有歷史排除來源後跑到 380 sources、873 edges、0 diagnostics；它是本地 scanner 結果，尚不等於正式 Architecture evidence 三命令及 CI 收據採入。P2052 的來源成本連動仍須另行正式量測。

本地診斷明列 `acceptance:false`。正式 Canvas 在目前合成來源仍受既有 `R386_CANVAS_COST_SOURCE` 阻擋；native 新片段仍需官方 CI census／成本。交付不冒稱正式雙分片、Native 六片、ME／AE 或可合併全綠。原產生器及實際阻擋輸出隨索引提供；取得真 CI 原件並採入最終具名分支後才可核收。
