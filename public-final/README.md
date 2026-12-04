# #563 公開提交的雙父驗收

#563 公開分支從 `0a476fc21f91a9247403d2dad15749c10411088e` 快轉至 `5217840bbf8ab3efab2ebfd6245637bfaee55479`。受測樹的第一個父提交 `dc859aebb37914008fc56bf595d5b186cf9473a3` 提供一個測具與四個成本／收據檔；第二個父提交 `0a476fc21f91a9247403d2dad15749c10411088e` 保留 320 個證據檔，涵蓋兩份架構來源及突變全表。原始 Git 差異與兩側檔案逐一對回父提交。[公開提交](https://github.com/ZhiQiYang/geometry-axiom/commit/5217840bbf8ab3efab2ebfd6245637bfaee55479) · [合流輸入](join-dc859aebb-0a476fc21.json) · [公開分支回讀紀錄](publish-47295520985.json)

| 驗收 | 實際結果 |
|---|---|
| 兩位父提交的證據保留檢查 | 兩道均為 0 |
| 原架構檢查 | 374 個受管來源、317 個排除項；檢出原始工作 47287186394 與 47288019690 的兩份收據 |
| 物化及原突變全表檢查 | 均為 0。152 筆中 143 killed、1 crashed、5 equivalent、3 retired，0 survived、invalid、stale、blocked |
| 面刪除按鍵測具 | 12/12，零略過 |
| 來源料單測具 | 16/16，零略過 |

原始套件含兩個 JSON 及七組標準輸出與錯誤輸出，共 16 個 ZIP 成員、23,717 bytes；SHA-256 為 `5a10c45a5a878e80f9c4daf31beb62c28c5f6652609ec5e88f6a259862e950d8`。本頁的數字均從該 ZIP 讀出。工作處理的完整架構輸入鍵為 `ea309de738bb09b40d7f9f9b8a1cf0c782bd3bbbf0bdd12c2c593d03058da0f7`。[原始 ZIP](15820769876.zip) · [原驗收工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47295520985) · [兩份架構來源的逐 blob 比對](../public-comparison/README.md)

這次驗收對應 #563 的公開提交與上列七道檢查；第 5 線的 H3 census、P5193／P5353 成本與 P5353 實機紅點另有固定紀錄。[H3 成本與實機證據](https://github.com/ZhiQiYang/geometry-axiom/blob/90a040da79f9d18be562e3029c362acbb21e52f6/README.md)
