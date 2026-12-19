# PF-4B App：從正式鋪排明取獨立網格

本片是 issue #535 工作包 H4 的 PF-4B App 整合候選。原實作 PR #515 已存在，固定來源 head 為 `d0025eb225b08f0179883b6ebd9b10e79e401442`，層級為 L2；本輪未推送、未合流，也未取得 L4 使用者核收。公理層.md 不修改。R02 其它子項不因局部測試升級。

## 固定相依與採入順序

| 相依 | 完整版本 |
|---|---|
| main | `16f64b652bf9100c8db1d563dbba5b1c7f42a459` |
| PF-4B native #474 來源 | `1d1e9fc2e75d00580c31d6b47e1ad22b2556f79d` |
| PF-4B App #515 來源 | `d0025eb225b08f0179883b6ebd9b10e79e401442` |
| 本輪逐片基底／tree | H4 交付索引內各片完整 SHA 與 apply-check 原始輸出 |

採入順序是固定 main → H4-01 T／P → PF-6 App T／P → PF-4B 原生 T／P → 本片 T／P。只移植 #515 自身差異及審查修正，不採入舊 B 相依合成 commit；保留前片仲裁、PF-6 與 #533 的 beam／reuse／料單。舊 evidence 不作為本片驗收原件，隔離來源測試不代表整列已驗。

#474 的 P474-1 正式 census／成本仍待官方原件核收；P474-2 由本輪需求帳累積記錄原生週期子集與 App L2 邊界，P474-3 採用根物件頂層鍵的精確 guard 敘述。#515 L515-1 以逐片差異移植修正，L515-2 以既有 PR #515 的 L2 事實修正。不得改舊 golden、手填計數或用局部綠燈冒稱正式通過。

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

Session 先呼叫 `prepareExternalPreview({kind:'pf4b'})`，等待期間沒有新 lease、不送 HTTP；回來重核專案、面、frame、session、revision、輸入與取消狀態才取得租約。精確 lease 物件沿 transport／workspace 傳至 `panelFillSnapshotPost`；POST 邊界呼叫 `prepareExternalPreview({kind:'pf4b',owner})`，等待後執行 `assertTimberPreview(owner)`，再次重核原 session、ready 與 body。相同 kind 的別個物件不能放行。前置拒絕是 sent:false，沒有假 requestId。

原生 PENDING 且本次沒有 token 時，只釋放本次新 lease，不取消另一功能的候選。未知或成功回覆缺 token 時仍保留 owner。回收迴圈遇畸形快照回執，保留該筆 request／session／snapshot pending 集合並繼續其它回執，最後才報未完成，不能先 history-abort。reload 後取得編輯權的 H4-01 `preview-recover-exclusive` 也辨識 typed snapshot 孤兒候選；清理不提交 World 或新增歷史。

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

T 包含 native owner、Session／host／workspace／HTTP 契約、P5073 strict Canvas module、獨立 .gcanvas 冷開診斷，以及真 bridge＋正式 Session／ReferenceWorkspace／app POST／Python adapter 的跨功能交錯案例。後者僅替換 DOM 與 fetch 封裝，候選與幾何由真 native 產生，不等於 Chromium 驗證。各層具名撤回跑相同完整 suite 的 0／1／0；command、exit、失敗理由、來源、binary 與原生 raw 放交付索引。缺依賴、來源 stale、解析錯誤、啟動失敗與 timeout 不計成功。

P5073 測試碼涵蓋真 Chromium 1400×900／390×844 一般面內入口、明選、逐值預覽、取消零寫入、確認只一筆、undo／redo 及雙向修改。冷開診斷碼使用完整 .gcanvas、新服務與新 browser profile 核對獨立性。**本輪尚未實跑真 Chromium、Canvas 雙分片或冷開，不把測試碼存在當作通過。** fixture 建立使用明列 native 命令，快照入口及後續操作使用指標／鍵盤；這也不等於全程 UI 建立前置資料的 L4 核收。

確認前後只將 `cx`／`cy`／`hasPos` 三個 D12／I14 展示欄位獨立核對，其餘 D29 row 全欄必須逐值相同。既有 `renderObjects` 會替普通新卡寫畫布位置；既有 W3 原生實驗曾核對 definition hash／revision、identity、grid-query 與 undo 筆數不變，但保存用宿主 project revision 會改變；本輪是否重驗須看交付原件，不能沿用舊實驗作本輪驗收。測試等讀回及排卡完成後才固定正式 dump，避免把尚在途的展示寫入誤當成開啟編輯器造成的變更。

依 D59 身分帳 v1 的既定範圍，普通網格不新增永久身分 mark；本片確認應保持啟用中的 ledger 完全相同，並只讓原生 `newid.gridSystem` 前進。測試不擴充身分帳範圍，不把配號器與永久身分 mark 混為一項。

新套件用原 `tests/native_registry.py --init-suite`；新 Canvas 用原 `canvas_registry.js stage-module`；新架構來源／排除用原 `architecture_contract.fragment_manifest_files`。未手填 census、成本、舊 golden、mutation 帳本或架構衍生收據。

新增 snapshot POST 使既有 iframe router 作者來源 pin 需要重審；本輪交付索引記錄 before／after／driver SHA 與 source review，再以官方 encoder 更新作者片段。不沿用 W3 的舊 pin 或 scanner 統計，也不把來源審查當作正式 Architecture evidence 收據採入。

本地診斷明列 `acceptance:false`。新 Native／Canvas 片段保留官方 initializer 的 pending 狀態，正式 census／成本由套用端取得真 CI 原件後核收。交付不冒稱 Canvas 雙分片、Native 六片、ME／AE 或可合併全綠；實際驗證與未驗項目以最終交付原件為準。
