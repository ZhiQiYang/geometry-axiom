# H3 唯讀面與 B188 刪除快捷鍵

隔離基底 `70ca10ee401c708577ee6a22968033d343ae3494` 的 B188 測試執行正式快捷鍵與刪除函式，未載入 H3 所用的 `feReadonly`。相同 12 項原測試有 10 項因找不到函式而失敗。T 在原範圍檢查中加入唯讀面與衍生骨架執行路徑，於 `B188_D04_SHIPPING_READONLY_GUARD` 轉紅。P 直接載入產品的判斷函式，12/12 通過。普通角材仍送出原生刪除指令，受保護的選取則完整保留；鍵盤處理器攔下 Delete 和 Backspace，直接呼叫刪除函式也不會送出指令。[T](https://github.com/ZhiQiYang/geometry-axiom/commit/90f2f18a8e8de97be66ed7e69563a08950a0f6a2) · [P](https://github.com/ZhiQiYang/geometry-axiom/commit/2fe7029b8039ce827c6397cf4731d67690e0b7f6)

對同一產品分別撤掉鍵盤與直接刪除保護，各有一項失敗；原斷言分別為 `B188_D04_PROTECTED_KEY_CONSUMED` 與 `B188_D04_PROTECTED_ZERO_EFFECTS`。各自復原後均回到 12/12。單獨撤回測具修正也確實重現具名紅燈。完整 9 次 TAP、stderr 與逐項摘要保存於原 ZIP，SHA-256 為 `0c662a0579860490c9b3e2e2eb3ec4081e2cc1259254c25add94fe80f2105a5a`。[原始輸出](b188-h3-delete-controls.zip) · [逐次摘要](summary.json) · [GitHub 作業](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290814053) · [固定載具](https://github.com/ZhiQiYang/geometry-axiom/blob/985f743d4360870fab2d3fe5fb99a597ed62a1af/verify.py)

驗證層級為 L2。這組 Node 測試執行應用程式內的處理器，DOM 與傳輸由測具提供。第 12 項合併後仍須在真 main 實際走兩種瀏覽器寬度。[正式單套量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290827238)
