# 第 11 項　空間頂面副本與完成面草稿返回

隔離產品 [#562](https://github.com/ZhiQiYang/geometry-axiom/pull/562) 是 L2。H4 原件十片、與 #560 的合流父、測試 T、修復 P 和單行撤回都以 Git SHA 固定。[版本](seam.json)、[H4 原始十片樹](h4-series.json)、[合流父](base.json)、[衝突路徑](conflicts.json)。

## 操作與結果

從保存的空間選頂面只讀取來源。明選複製後，在既有 15 支角材的存檔中產生 3 號獨立放置面，原點 [0, 0, 3000]，U、V、N 分別為 +X、+Y、+Z，原空間仍是 1 筆。修前兩寬都已複製但進不了編輯表單。修後兩寬都可編輯，在同一張草稿輸入名稱、進工程規格、按「返回原面鋪排」，核原名稱、框架、未選的結構側、場景與復原歷史。單獨撤回呼叫端一行重新出現相同失敗。

另一條流程從 PDF 校準、描繪、建立空間，取得模型內的 7 號頂面、複製成畫布的 2 號獨立面，逐項比對世界框架、輪廓與孔清單、單筆復原、原模型內容。這張 PDF 的孔清單為空。有孔輪廓由 H4 原 Node 具名撤回驗證。原 S4 的斷言和 30 秒等待保留，載具在原操作上加入開場導覽處理、真實捲動及逐次指標命中紀錄。#552 另用固定的七份原件，自相同產品從 PDF 走完全程，兩寬各 47/47。

| 視窗寬度 | 流程 | 原件 |
|---:|---|---|
| 1400 | 修前 | [操作紀錄](run-47086034906/space11-seam-before-1400-43ef9d1d5374075126d7ee70dc43af2a0adf4ba7/result.json)、[操作畫面](run-47086034906/space11-seam-before-1400-43ef9d1d5374075126d7ee70dc43af2a0adf4ba7/screens/11-current-copy-held-before-form.png) |
| 1400 | 修後 | [操作紀錄](run-47088713082/space11-seam-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/result.json)、[操作畫面](run-47088713082/space11-seam-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/screens/11-unsubmitted-form-returned.png)、[工程規格返回鈕](run-47088713082/space11-seam-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/screens/11-material-source-return.png) |
| 1400 | 單行撤回 | [操作紀錄](run-47086575217/space11-seam-before-1400-2970a9dbb8b34fa3787b02ad3da0af6858458861/result.json)、[操作畫面](run-47086575217/space11-seam-before-1400-2970a9dbb8b34fa3787b02ad3da0af6858458861/screens/11-current-copy-held-before-form.png) |
| 1400 | PDF 至 H4 S4 修前 | [原判準與點按](run-47088713082/space11-s4-before-1400-8f2647662d158aae2693cae656acbe0160cf06c9/walk_flow.A-1400.result.json)、[原始腳本](run-47088713082/space11-s4-before-1400-8f2647662d158aae2693cae656acbe0160cf06c9/h4-original-walk.js)、[執行腳本](run-47088713082/space11-s4-before-1400-8f2647662d158aae2693cae656acbe0160cf06c9/h4-s1-s4.js) |
| 1400 | PDF 至 H4 S4 修後 | [原判準與點按](run-47088713082/space11-s4-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.A-1400.result.json)、[原始腳本](run-47088713082/space11-s4-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/h4-original-walk.js)、[執行腳本](run-47088713082/space11-s4-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/h4-s1-s4.js) |
| 1400 | PDF 至 #552 全流程 | [A 18/18](run-47086378849/form-main-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.A-1400.result.json)、[B 24/24](run-47086378849/form-main-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.B-1400.result.json)、[C 5/5](run-47086378849/form-main-after-1400-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.C-1400.result.json) |
| 390 | 修前 | [操作紀錄](run-47088713082/space11-seam-before-390-8f2647662d158aae2693cae656acbe0160cf06c9/result.json)、[操作畫面](run-47088713082/space11-seam-before-390-8f2647662d158aae2693cae656acbe0160cf06c9/screens/11-current-copy-held-before-form.png) |
| 390 | 修後 | [操作紀錄](run-47088713082/space11-seam-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/result.json)、[操作畫面](run-47088713082/space11-seam-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/screens/11-unsubmitted-form-returned.png)、[工程規格返回鈕](run-47088713082/space11-seam-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/screens/11-material-source-return.png) |
| 390 | 單行撤回 | [操作紀錄](run-47088713082/space11-seam-before-390-2970a9dbb8b34fa3787b02ad3da0af6858458861/result.json)、[操作畫面](run-47088713082/space11-seam-before-390-2970a9dbb8b34fa3787b02ad3da0af6858458861/screens/11-current-copy-held-before-form.png) |
| 390 | PDF 至 H4 S4 修前 | [原判準與點按](run-47088713082/space11-s4-before-390-8f2647662d158aae2693cae656acbe0160cf06c9/walk_flow.A-390.result.json)、[原始腳本](run-47088713082/space11-s4-before-390-8f2647662d158aae2693cae656acbe0160cf06c9/h4-original-walk.js)、[執行腳本](run-47088713082/space11-s4-before-390-8f2647662d158aae2693cae656acbe0160cf06c9/h4-s1-s4.js) |
| 390 | PDF 至 H4 S4 修後 | [原判準與點按](run-47088713082/space11-s4-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.A-390.result.json)、[原始腳本](run-47088713082/space11-s4-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/h4-original-walk.js)、[執行腳本](run-47088713082/space11-s4-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/h4-s1-s4.js) |
| 390 | PDF 至 #552 全流程 | [A 18/18](run-47086378849/form-main-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.A-390.result.json)、[B 24/24](run-47086378849/form-main-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.B-390.result.json)、[C 5/5](run-47086378849/form-main-after-390-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/walk_flow.C-390.result.json) |

## 測具和原始失敗

T 與單行撤回都以 `SPACE11_H4_CURRENT_COPY_REJECTED_AS_FOREIGN_CONTINUATION` 退出 1。P 的兩套 Node 測具共 19/19，包含舊草稿身分、假書籤、跨工作階段、非同步原生讀取過期及外來 frame 的拒絕。六個 H4 原撤回逐一取得 0／1／0。[T](run-47086575314/join-before-8f2647662d158aae2693cae656acbe0160cf06c9/named.log)、[P](run-47086575314/join-fixed-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/all.log)、[撤回](run-47086575314/join-withdrawn-2970a9dbb8b34fa3787b02ad3da0af6858458861/named.log)、[六份撤回](run-47086575314/join-fixed-0a01fc5ff019729a2e6ea70a3f33c86f34740e87/h4-original-withdrawals/manifest.json)。

最初試跑另保留兩種操作問題。手機工具列需橫捲至檢查器，工程規格的來源區塊需實際展開。S4 頂面與複製鈕原座標未扣除捲動及遮擋。正式補跑已逐次比對指標命中對象，所有早期結果保留。[最早修前](run-47086034906/receipt.json)、[初次修後](run-47086378849/receipt.json)、[初次撤回](run-47086575217/receipt.json)、[操作修正後](run-47088713082/receipt.json)。

## 正式產品重走

等第 4 線與 H4 正式產品接入 main，在專用載具分支執行 `python dispatch-space11.py --main`。它確認 #560 的合併收據、讀取當下 main 完整 SHA，並只送第 11 項的兩寬。載具會真開面、透過手機工具列進檢查器、複製保存頂面，再從工程規格返回同一草稿。此處保存的是隔離樹結果。 [固定載具](https://github.com/ZhiQiYang/geometry-axiom/blob/326dd627ac0a6c5bdbe938f238147f65cb71a701/dispatch-space11.py)。

各 `receipt.json` 記錄 GitHub artifact ID、下載 ZIP 的 SHA-256 及各原始檔的 SHA-256。[原生量測 18/18](run-47086411411/native-suite-measurement/report.json)、[原生接入量測 1/1](run-47086411589/native-suite-measurement/report.json)。

兩份量測由官方 importer 取得 GitHub 原始資料後，產出六個裁判與成本檔，另存於接在 P 後的獨立提交。[導入的原始包與六個檔案雜湊](run-47090224517/receipt.json)、[提交](https://github.com/ZhiQiYang/geometry-axiom/commit/a45857bfee599f71433d8b0370ac6d7a1db49135)。
