# R03 包樑 S2 獨立審查

## 結論與範圍

在「單一直樑 + 完整明選單面的可定幾何研究 oracle」範圍，未發現阻擋。13 組手算幾何已逐值人工核對；現有 7 個測試親跑通過；另 11 組合法幾何、37 組非法輸入追加檢查共 48/48 通過。這些數字不代表完整逐支骨架、原生生成器、App 或施工驗收。

本目錄只新增審查證據，沒有更動原 T 的 cases.json、期望值或產品程式。probes.py 只讀 cases.json 的 input，未讀 expected；追加 expected 在腳本中獨立明列。所有合法／非法檢查也驗證輸入未被改寫。

## 當次來源與重新執行

- 執行時間 UTC：`2026-12-08T09:28:07.912734+00:00`。
- HEAD：`78b67e78c4792a21e4c2d6144e69bbffbb65d8b2`。
- root 修正 registry descriptor 後 amend O commit；本次在新 HEAD 完整重跑原來同一份 probes.py 與原有 7 個測試，重新擷取 stdout／stderr／exit code，沒有只替換舊紀錄中的 HEAD。
- 讀入前後四個來源檔的內容 blob 完全相同；另已核對與前次審查的四檔 bytes 相同。probes.stdout 保存本次實際前後 HEAD、blob、SHA-256。
- probes.py SHA-256：`7d92bc37ba25e57b2b3e4c664897886c6b1bcf2e9637148dcc254bf995cfb4f6`，與前次執行相同。

| 檔案 | Git blob SHA |
|---|---|
| oracle.py | `c5e6d62af3cb357f390f665f0a1a3081008ead02` |
| cases.json | `1e87447c641d8af0726bdbd955e9c14dbed65afe` |
| test_r03_beam_wrap_geometry_oracle.py | `db10aa46216f9b103346c2f2d33eee29ed1afc31` |
| README.md | `a0653f6d5a7c71397ddae76fcd8f8298c86d20e0` |

## 檢查與判讀

- D14 奇寬分配、負座標、1 mm 樑寬與計算後超界均符合明示整數算式。
- n=sN，包含 N=−z/side=−1、明選寬向 u、沿 y 樑與側面 n=−x；板背使用 (U,sV,n)，未把側封改成 z 向判斷。
- 各層用正體積相交；板木分界、設計面接觸、平面角點／共邊、分離均未冒充相交。
- 僅觀察明選面的寬帶必要條件，沒有以整樑 width<A 宣告整樑無解，也未套用 I19 狹窄 RC 例外。
- 每層巢狀輸入缺欄／未知欄、布林／浮點／非法方向、負尺寸、零尺寸與 D1 世界角點超界均具名拒絕。
- board_back_bounds 的名稱保留，但 source/README 已明示是未裁切 F 的映射，不是有效 G；beam 是本計算比較盒，不因此變成正式 bN 或 D41 明選障礙。
- members/support_relations 保持 null；complete_wrap/product_authorized/native_validated 保持 false。沒有 FIXED→RC、跨宿主承接或零支成功的宣稱。

## 可重跑與原始輸出

```sh
python -B /tmp/r03-beam-wrap-s2/independent-review/probes.py /workspace/scratch/7fc8b8152ac3/geometry-axiom
```

- probes.py：48 組可重跑檢查，含完整輸入及獨立指定 expected。
- probes.stdout／probes.stderr／probes.exit-code：本次原始輸出與 exit 0。
- fixture-suite.stdout／fixture-suite.stderr／fixture-suite.exit-code：原有 7 測試本次原始輸出與 exit 0；unittest 將結果寫在 stderr。
- commands.json：實際命令列、工作目錄、exit code。
- manifest.json：本目錄檔案 SHA-256（manifest 本身除外）。

## 既有垂直面能力與未驗證項目

讀源發現 `tests/test_panel_fill_support.py::test_R43_negative_structure_side_and_vertical_frame_real_footprints`（LF 188–206）：垂直面 O=(1000,0,0)、U=+Y、V=+Z、N=+X、h=30，經一般 D7 放置兩支 boundary、一支 primary，驗同宿主真 footprint 的 R43 承接。另 `tests/test_panel_fill_host.py::test_R41_vertical_frame_uses_normal_depth`（LF 44–53）測明選 b20 的垂直面法向裁切。

本審查者僅讀這兩個既有測試來源，未親自重跑它們；不可把本目錄紀錄說成其同 head 原生實跑證據。root 的另行原生驗證由 root 自己提供獨立證據，不列入本目錄的 48+7 結果。這些既有來源支持「一般核心可表示完整明選的獨立垂直面與合法放材」的既有設計，不會從房間與樑補出 R03 完整側封、轉角或跨面骨架。

本次未驗：完整逐支位置／料長／承接清單、R03 原生生成、App 確認入口、一般畫面可見可選、尺寸與來源面板、undo/redo、儲存冷開、完整 CI、交叉樑、斜樑、柱孔樑組合。審查結論不能作為這些項目的通過證據。
