# R03 第 05 片：平釘天花骨架（獨立 RC 柱）

驗收基準是 `公理層.md` R⟨FT2⟩ W-C1～W-C8，以及決策佇列 2026-12-10「新柱框與
10-18 柱面短段：照 12-02 全文」（使用者選項 1）。本文件只說明產品落點，不新增規則；
條文沒寫的情形一律拒絕，不在此補。

## 身分

- 模板身分 `flat-ceiling-rc-column/1`，不發 `/2`。
- policyFingerprint：`0d996e5ee5f0ff98faa8d57120bc6a434e122d03948408c08b2d075c642cfe53`
  ＝ `flat_ceiling_rc_column.h` 內 `WOOD_FLAT_RC_COLUMN_POLICY_DESCRIPTOR` 的 SHA-256。
- `flat-ceiling/1`、`/2` 的身分、排法與次序不變。

## 範圍（W-C1）

- 四邊無孔矩形外環；完成面框架 XY 原點 0、U=+X、V=+Y、N=+Z；角材寬 A=27。
- 零或多根互離的獨立柱。每根柱都要明選正式 `c<ID>` 與一筆 N1 柱補資料；
  `sources.rc` 是陣列，一筆對一根，不靠名稱或座標配對。
- 獨立柱：在角材層 q∈[t,t+h] 有正體積、在外環內部、不碰外環、不碰其他柱。
- 拒絕：柱碰外環或超出 → `UNSUPPORTED_SCOPE`；兩柱相接 → `UNSUPPORTED_SCOPE`＋
  `COMPOSITE_RC_BOUNDARY`；只與板層相交或只接觸角材層 → `UNSUPPORTED_SCOPE`＋
  `COLUMN_LAYER_SCOPE`；未明選但在兩層內有效的 RC → `UNSUPPORTED_SCOPE`（不略過）。
- 門檻 X 必須 ≤ A（柱周板邊承接以 X≤A 為前提）；X>A → `UNSUPPORTED_SCOPE`。

## 柱邊料（W-C2、W-C3）

- 平行主支的兩邊：primary／2，外環到外環整支連續（kind `column:parallel`）。
- 垂直主支的兩邊：secondary／3，at-face，`between` 兩支平行柱邊料（kind `column:perpendicular`）。
- 每支 at-face 只認 R41 完整來源鍵 `[["c<ID>:<u-|u+|v-|v+>",0,1]]`。
- 次序：外圍 → 外牆平行材 → 全部平行柱邊料 → 全部垂直柱邊料（各按柱 id、側鍵）→ 主支 → 副支。
- 成功時 D41 障礙集合恰為明選的柱，依 id 排序。

## 拒絕與診斷（W-C4～W-C8）

| 情形 | code | detail |
|---|---|---|
| 主支穿過柱 | `MAIN_COLUMN_CONFLICT` | `RC_COLUMN` |
| 主支寬度帶碰柱邊料 | `MAIN_COLUMN_CONFLICT` | `COLUMN_EDGE_MEMBER` |
| 柱邊料與牆邊料、外圍、其他柱或其他柱邊料正面積重疊 | `COLUMN_EDGE_NO_ROOM` | `COLUMN_EDGE_NO_ROOM` |
| 垂直柱邊料短於 min_piece＝A（等於可） | `UNSUPPORTED_SCOPE` | `COLUMN_SHORT_SIDE` |

- 主支不切段、不在柱面終止、不移柱；請改起鋪角或板長方向。
- 相切零面積不算碰撞；0<g<27 的窄條不放副支（2026-10-18 🔒），其餘由完整原生驗證
  決定（例：x=60 由 R43 拒絕，保留原生原因 `NATIVE_INVALID`）。
- 副支與垂直柱邊料相撞：柱邊料已完整供應者不重放，列在 `columnSupplied`；
  不足時不自動平移，回 `POLICY_RULE_CONFLICT` 並列衝突（W-C8 未給專用碼，見交付報告）。
- 有 detail 的失敗回覆多 `detail` 與 `diagnostic` 兩欄：fillId／hostId／gridId、
  主支完整來源鍵、方向、A／B、J、柱 id 或側鍵、交集、受阻區間、可重選的起鋪角與板長方向。
  沒有 detail 的失敗回覆維持原 `{ok,code,error}`。

## 驗證入口

```sh
PYTHONPATH=tests GEOMETRY_TEST_BRIDGE=<fresh bridge> python3 -B -m unittest test_framing_template_rc_column test_h2_column_scope -v
PYTHONPATH=tests python3 -B -m unittest test_framing_template_rc_column_w -v
node --test tests/test_framing_rc_column_session.js
python3 -B tests/diagnostics/r03_rc_column_w_withdrawals.py --out <new dir>
python3 -B tests/diagnostics/r03_rc_column_native_withdrawals.py --out <new dir>
```

G 原件（`tests/r03_rc_column_oracle/`）照原 byte pin 保留，只在條文與 G 一致的情形逐支比對；
主支穿柱等 12-10 差異處，以條文為準，不改 G。
